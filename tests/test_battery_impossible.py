"""A battery whose firmware gives an impossible voltage, or nothing at all.

An old laptop's firmware gave 20.48 V for a pack of 14.8 V nominal, a byte
0x01 for its model and a charge of zero with no capacity: the card showed
an empty «Model:» and «Charge: — (0.0 Wh)». What a pack can't read is
dropped, and a battery left with nothing says so in one sentence.
"""

import pathlib
import tempfile
import unittest
from unittest import mock

from silux import report, volcado
from silux.collector import Collector
from silux.i18n import _
from silux.providers import battery
from silux.providers.base import Draft
from tests import pantalla, qt
from tests.interval import fake_clock, next_snapshot
from tests.test_equipos import EQUIPOS, foto

try:
    from PySide6.QtWidgets import QApplication
except ImportError:                                    # pragma: no cover
    QApplication = None

VOSTRO = EQUIPOS / "celeron-560"
BAT0 = "sys/devices/LNXSYSTM:00/LNXSYBUS:00/PNP0C0A:00/power_supply/BAT0"


def vostro_at_20_v():
    """The Vostro's dump with its battery as its prueba9 report read it,
    20.48 V for a pack of 14.8 V nominal; by the prueba13 it reads 0 V."""
    import shutil

    tmp = tempfile.mkdtemp(prefix="silux-vostro-")
    copy = pathlib.Path(tmp) / "celeron-560"
    shutil.copytree(VOSTRO, copy, symlinks=True)
    (copy / BAT0 / "voltage_now").write_text("20481000\n")
    return copy

# The same battery as its prueba7 report recorded it: no voltage at all.
BEFORE = {"charge_now": "0", "current_now": "1000", "cycle_count": "0",
          "manufacturer": "", "model_name": "\x01", "present": "1",
          "serial_number": "0", "status": "Not charging", "technology": "Unknown",
          "type": "Battery", "voltage_min_design": "0", "voltage_now": "0"}


def _read(**fields):
    with tempfile.TemporaryDirectory() as tmp:
        root = pathlib.Path(tmp)
        folder = root / "BAT0"
        folder.mkdir()
        for name, value in {"type": "Battery", "present": "1", **fields}.items():
            (folder / name).write_text(f"{value}\n", encoding="utf-8")
        with mock.patch.object(battery, "POWER_SUPPLY", root):
            draft = Draft()
            battery.Batteries().collect(draft)
    return draft.batteries[0]


class TestWhatAPackCanRead(unittest.TestCase):

    def test_a_voltage_no_pack_of_that_nominal_has_is_dropped(self):
        b = _read(voltage_now=20481000, voltage_min_design=14800000,
                  charge_now=0, current_now=1000)
        self.assertIsNone(b.voltage_v)
        self.assertEqual(b.impossible_voltage_v, 20.481)
        self.assertIsNone(b.power_w)
        b = _read(voltage_now=4000000, voltage_min_design=11100000)
        self.assertIsNone(b.voltage_v)

    def test_full_and_nearly_empty_are_possible(self):
        for now, nominal in ((16800000, 14800000), (12600000, 11100000),
                             (8400000, 7600000), (9600000, 14800000)):
            with self.subTest(now=now, nominal=nominal):
                b = _read(voltage_now=now, voltage_min_design=nominal)
                self.assertEqual(b.voltage_v, round(now / 1e6, 3))
                self.assertIsNone(b.impossible_voltage_v)

    def test_without_a_nominal_nothing_is_judged(self):
        self.assertEqual(_read(voltage_now=20481000).voltage_v, 20.481)

    def test_a_control_byte_is_no_model(self):
        b = _read(model_name="\x01", manufacturer="SMP")
        self.assertIsNone(b.model)
        self.assertEqual(b.manufacturer, "SMP")

    def test_a_zero_charge_with_nothing_to_set_it_against_is_no_charge(self):
        self.assertIsNone(_read(charge_now=0, voltage_min_design=14800000).now_wh)
        # With its capacity, zero is an empty battery.
        self.assertEqual(_read(charge_now=0, charge_full=4400000,
                               voltage_min_design=14800000).now_wh, 0)

    def test_the_vostro_has_no_data(self):
        b = foto(VOSTRO)[0].batteries[0]
        self.assertTrue(b.without_data)
        self.assertEqual((b.voltage_v, b.design_voltage_v), (None, 14.8))
        earlier = vostro_at_20_v()
        self.addCleanup(__import__("shutil").rmtree, earlier.parent)
        b = foto(earlier)[0].batteries[0]
        self.assertEqual((b.impossible_voltage_v, b.design_voltage_v), (20.481, 14.8))
        self.assertIn("- Voltaje descartado: 20.48 V", report.build(foto(earlier)[0]))


@unittest.skipIf(QApplication is None, "no PySide6")
class TestOnThePage(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.app = qt.app()

    def _page(self, snapshot):
        from tests.test_interface_language import visible_texts

        with pantalla.Ventana(snapshot) as window:
            window.select_section("Batería")
            for _turn in range(3):
                self.app.processEvents()
            page = window.stack.currentWidget()
            view = next(w for w in page.findChildren(object) if hasattr(w, "carga"))
            # The visible texts, and why the charge's «—» is: on hover, not a
            # page titled «Batería sin datos» (docs/convenciones.md).
            return visible_texts(page) + [view.carga.toolTip()]

    def test_the_impossible_voltage_is_said_not_shown(self):
        earlier = vostro_at_20_v()
        self.addCleanup(__import__("shutil").rmtree, earlier.parent)
        texts = self._page(foto(earlier)[0])
        self.assertIn(_("bat.nodata.impossible").format(tension="20.48 V",
                                                        nominal="14.80 V"), texts)
        self.assertFalse([t for t in texts if "Wh" in t], texts)

    def test_the_battery_of_the_first_report_has_no_data_either(self):
        with volcado.mounted(VOSTRO) as root, fake_clock() as clock:
            folder = root / BAT0
            for name, value in BEFORE.items():
                (folder / name).write_text(f"{value}\n", encoding="utf-8")
            collector = Collector()
            try:
                collector.snapshot()
                snapshot = next_snapshot(collector, clock)
            finally:
                collector.close()
        self.assertIsNone(snapshot.batteries[0].impossible_voltage_v)
        texts = self._page(snapshot)
        # 0 V and no charge: the pack isn't answering.
        self.assertTrue(snapshot.batteries[0].zeroed)
        self.assertIn(_("bat.nodata.zeroed"), texts)


class TestAnImpossibleDesignVoltage(unittest.TestCase):
    """atom-n470's firmware gives 114.54 V as the design voltage of a 41 Wh
    pack, a unit gone wrong: no computer's battery is above 60 V (ES1, IEC
    62368-1). It isn't shown; its «—» says what was given."""

    def setUp(self):
        from tests.test_equipos import shared_snapshot

        self.battery, = shared_snapshot(EQUIPOS / "atom-n470").batteries

    def test_dropped_and_kept_to_say_so(self):
        self.assertIsNone(self.battery.design_voltage_v)
        self.assertEqual(self.battery.impossible_design_voltage_v, 114.54)
        # Its energy is in µWh: nothing was worked out from that voltage.
        self.assertEqual(self.battery.design_wh, 41.04)

    def test_a_plausible_one_stays(self):
        from tests.test_equipos import shared_snapshot

        battery, = shared_snapshot(VOSTRO).batteries
        self.assertEqual(battery.design_voltage_v, 14.8)
        self.assertIsNone(battery.impossible_design_voltage_v)

    def _atom(self, **changed):
        """atom-n470's battery as its dump has it, with `changed` written
        over its files (None takes one out)."""
        folder = EQUIPOS / "atom-n470" / "sys" / "class" / "power_supply" / "BAT0"
        fields = {p.name: p.read_text().strip() for p in folder.resolve().iterdir()
                  if p.is_file()}
        fields.update(changed)
        return _read(**{k: v for k, v in fields.items() if v is not None})

    def test_a_voltage_now_above_any_pack_is_dropped_too(self):
        # The same firmware giving the voltage now in the same wrong unit:
        # with its nominal dropped, nothing else would catch it.
        pack = self._atom(voltage_now="114540000")
        self.assertIsNone(pack.voltage_v)
        self.assertEqual(pack.impossible_voltage_v, 114.54)

    def test_no_capacity_worked_out_from_an_impossible_voltage(self):
        # The same pack in mAh: with both voltages impossible there is no
        # nominal to turn charge into energy, and none is made up.
        pack = self._atom(voltage_now="114540000", energy_full_design=None,
                          energy_full=None, energy_now=None,
                          charge_full_design="3600000", charge_full="2000000",
                          charge_now="1800000")
        self.assertIsNone(pack.design_voltage_v)
        self.assertIsNone(pack.design_wh)
        self.assertIsNone(pack.full_wh)

    def test_not_for_other_programs(self):
        from silux import cli
        from silux.model import to_jsonable
        from tests.test_equipos import shared_snapshot

        snapshot = shared_snapshot(EQUIPOS / "atom-n470")
        self.assertNotIn("impossible_design_voltage_v", to_jsonable(snapshot)["batteries"][0])
        values, _missing = cli.got(snapshot, ["batteries.0.impossible_design_voltage_v"],
                                   identifiers=False)
        self.assertNotIn("114.54", " ".join(str(v) for v in values))

    def test_the_terminal_says_why(self):
        from silux import cli
        from tests.test_equipos import shared_snapshot

        text = cli.dump(shared_snapshot(EQUIPOS / "atom-n470"), cli.Style(enabled=False))
        self.assertIn(_("bat.na.designvoltage.impossible").format(voltage="114.54 V"), text)

    @unittest.skipIf(QApplication is None, "no PySide6")
    def test_on_the_page(self):
        from tests.test_equipos import shared_snapshot

        app = qt.app()
        with pantalla.Ventana(shared_snapshot(EQUIPOS / "atom-n470")) as window:
            self.assertTrue(window.select_section("Batería"))
            app.processEvents()
            page = window.stack.currentWidget()
            view = next(w for w in page.findChildren(object) if hasattr(w, "celda"))
            label = view.celda._values[_("bat.voltage.design")]
            self.assertEqual(label.full_text(), "—")
            self.assertIn(_("bat.na.designvoltage.impossible").format(voltage="114.54 V"),
                          label.explanation())

    def test_the_report_says_so(self):
        from tests.test_equipos import shared_snapshot

        self.assertIn("- Voltaje nominal descartado: 114.54 V",
                      report.build(shared_snapshot(EQUIPOS / "atom-n470")))


if __name__ == "__main__":
    unittest.main()


class TestNotInSensors(unittest.TestCase):
    """The Vostro's battery read 0 V (and 0 A) in its prueba13 report: Batería
    said it gives no voltage while Sensors showed «0.000 V» and «0.00 A». An
    impossible voltage (its prueba9's 20.48 V) neither."""

    def test_a_pack_without_a_readable_voltage_is_not_a_sensor(self):
        import shutil

        self.assertFalse([s for s in foto(VOSTRO)[0].sensors if s.device_key.startswith("bat")
                          or "BAT0" in s.key])
        earlier = vostro_at_20_v()
        self.addCleanup(shutil.rmtree, earlier.parent)
        self.assertFalse([s for s in foto(earlier)[0].sensors if "BAT0" in s.key])

    def test_a_readable_one_still_is(self):
        snapshot = foto(EQUIPOS / "i5-8350u")[0]
        self.assertTrue([s for s in snapshot.sensors if "BAT0" in s.key])
