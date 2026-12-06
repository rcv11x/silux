"""Home's Temperatures card, on every dump.

It repeated the processor's and the graphics card's temperatures, which
their own cards show just above (issue #1). On top now goes the part with
the least room to the first limit it declares (the hottest, when none
declares one); below, only what no other card shows.
"""

import unittest

from silux.i18n import _
from tests import qt
from tests.per_dump import per_dump
from tests.test_equipos import shared_snapshot


def _home(snapshot):
    from PySide6.QtWidgets import QApplication

    from silux.settings import Preferences
    from silux.ui.pages.home import HomePage
    from silux.ui.theme import palette_for

    qt.app()
    home = HomePage(palette_for(QApplication.instance(), "dark"), Preferences())
    home.apply(snapshot)
    return home


class TestEveryDump(unittest.TestCase):
    pass


def _check(self, folder):
    """Below, neither the processor nor the graphics card; on top, the least
    room; and no empty line."""
    snapshot = shared_snapshot(folder)
    home = _home(snapshot)
    self.addCleanup(home.deleteLater)
    card = home.temperaturas
    below = card.cifras.text()
    self.assertNotIn(_("home.temp.cpu"), below)
    self.assertNotIn(_("home.temp.gpu"), below)
    self.assertNotIn(_("home.temp.gpu.shared"), below)
    self.assertEqual(card.cifras.isVisibleTo(home), bool(below))
    readings = home._temperature_readings(snapshot)
    if not readings:
        return
    with_room = [r for r in readings if r[4] is not None]
    if with_room:
        least = min(r[4][0] for r in with_room)
        top = next(r for r in readings if r[0] == home._titular_de_temperaturas)
        self.assertIsNotNone(top[4], top)
        self.assertEqual(top[4][0], least)
    else:
        self.assertEqual(next(r[2] for r in readings if r[0] == home._titular_de_temperaturas),
                         max(r[2] for r in readings))


per_dump(TestEveryDump, "temperatures_card", _check)


class TestTheMemory(unittest.TestCase):
    """DDR5 at 32 °C headed the card «a 23 °C de su aviso»: the 55 °C its SPD
    hub warns at by default is an alarm threshold, far below its critical
    85 °C. Its room is measured to the critical one; its colour, not."""

    def test_its_room_goes_to_its_critical_limit(self):
        from silux import thermal
        from tests.test_equipos import EQUIPOS

        snapshot = shared_snapshot(EQUIPOS / "core-ultra5-245k")
        home = _home(snapshot)
        self.addCleanup(home.deleteLater)
        memory = next(r for r in home._temperature_readings(snapshot) if r[0] == "memory")
        self.assertEqual(memory[2], 32.0)
        self.assertEqual(memory[4], (53.0, thermal.CRITICAL))
        self.assertNotEqual(home._titular_de_temperaturas, "memory")


class TestOneSentence(unittest.TestCase):
    """«a 50 °C de la máxima de su ficha» beside «a 49 °C de su aviso» read
    as two things: every limit says the same sentence, with which limit and
    where it is in brackets."""

    def setUp(self):
        from silux.model import CpuInfo, Snapshot

        self.home = _home(Snapshot(monotonic_ns=0, cpu=CpuInfo()))
        self.addCleanup(self.home.deleteLater)

    def test_every_limit(self):
        from silux import thermal

        for which, name in ((thermal.HIGH, "home.temp.limit.high"),
                            (thermal.CRITICAL, "home.temp.limit.critical"),
                            (thermal.SHEET, "home.temp.limit.sheet")):
            with self.subTest(which=which):
                self.assertEqual(self.home._room_text(31.0, (49.0, which)),
                                 _("home.temp.room").format(grados="49 °C", limite="80 °C",
                                                            cual=_(name)))

    def test_at_it_and_past_it(self):
        from silux import thermal

        self.assertEqual(self.home._room_text(79.8, (0.2, thermal.HIGH)),
                         _("home.temp.at").format(limite="80 °C",
                                                  cual=_("home.temp.limit.high")))
        self.assertEqual(self.home._room_text(83.0, (-3.0, thermal.HIGH)),
                         _("home.temp.past").format(grados="3 °C", limite="80 °C",
                                                    cual=_("home.temp.limit.high")))

    def test_in_fahrenheit_a_difference_has_no_32(self):
        import dataclasses

        from silux import thermal

        self.home._prefs = dataclasses.replace(self.home._prefs, temperature_unit="f")
        self.assertEqual(self.home._room_text(30.0, (50.0, thermal.HIGH)),
                         _("home.temp.room").format(grados="90 °F", limite="176 °F",
                                                    cual=_("home.temp.limit.high")))


class TestTheShortLine(unittest.TestCase):
    """«Discos 39.9 °C (el más caliente de 2) · 2 ventiladores girando, el
    más rápido a 1430 RPM» took three lines in a large font. The line under
    the headline is short and in the secondary letter; its detail, in the
    tooltip."""

    def test_on_the_ryzen_9_7900(self):
        from tests.test_equipos import EQUIPOS

        home = _home(shared_snapshot(EQUIPOS / "ryzen9-7900"))
        self.addCleanup(home.deleteLater)
        card = home.temperaturas
        self.assertEqual(card.cifras.text(),
                         "Discos 29.9 °C · Memoria 24.8 °C · Ventiladores hasta 1327 RPM")
        self.assertEqual(card.cifras.toolTip(), "Discos: el más caliente de 3\n"
                                                "4 ventiladores girando, el más rápido a 1327 RPM")
        self.assertEqual(card.cifras.objectName(), card.detalle.objectName())
        self.assertEqual(card.cifras.font(), card.detalle.font())

    def test_one_disk_and_one_fan(self):
        import dataclasses

        from silux.model import DeviceKind, Sensor, SensorKind
        from tests.test_equipos import EQUIPOS

        snapshot = shared_snapshot(EQUIPOS / "i5-10400")
        fan = Sensor(key="nct/fan1", chip="nct6798", device="Placa", label="Fan 1",
                     kind=SensorKind.FAN, value=900.0, device_kind=DeviceKind.BOARD)
        snapshot = dataclasses.replace(snapshot, sensors=snapshot.sensors + (fan,))
        home = _home(snapshot)
        self.addCleanup(home.deleteLater)
        self.assertTrue(home.temperaturas.cifras.text().endswith("Ventilador a 900 RPM"))
        self.assertEqual(home.temperaturas.cifras.toolTip(), "1 ventilador girando, a 900 RPM")


if __name__ == "__main__":
    unittest.main()
