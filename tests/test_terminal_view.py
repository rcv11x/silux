"""The terminal's view, tried whole on a real machine: keys where names
should be, a long note where a row would do, readings nobody measures,
columns that touched, twenty Docker bridges, rows said twice, and no
--anonymous.
"""

import dataclasses
import io
import json
import os
import re
import unittest
from contextlib import redirect_stderr, redirect_stdout
from unittest import mock

from silux import cli, i18n, options, privacidad
from silux.i18n import _
from silux.model import NetworkInterface, UsbDevice
from tests.test_equipos import EQUIPOS, shared_snapshot
from tests.test_terminal_language import _run

PLAIN = cli.Style(enabled=False)


class Case(unittest.TestCase):
    def setUp(self):
        self.addCleanup(i18n.set_language, i18n.current())
        i18n.set_language(i18n.TERMINAL)
        self.snapshot = shared_snapshot(EQUIPOS / "5800x3d")

    def view(self, snapshot=None, only=None):
        return cli.dump(snapshot or self.snapshot, PLAIN, only)


class TestMissingData(Case):

    def test_by_the_datum_s_name_never_its_key(self):
        text = self.view()
        missing = text[text.index(_("cli.dump.missing")):]
        for note in self.snapshot.notes:
            with self.subTest(note=note.path):
                self.assertNotIn(f"• {note.path} ", missing)
                if note.what:
                    self.assertIn(f"• {note.what} ", missing)


class TestMemory(Case):

    def test_without_modules_a_short_row(self):
        self.assertFalse(self.snapshot.modules)
        memory = self.view(only=["memory"])
        self.assertRegex(memory, rf"\n  {_('cli.dump.modules')}\s+{_('report.need.root')}")
        self.assertNotIn(_("memory.elev.smbios"), memory)


class TestReadingsNobodyMeasures(Case):

    def test_not_in_the_view_nor_in_sensors(self):
        fixed = [s for s in self.snapshot.sensors if s.placeholder]
        self.assertTrue(fixed)
        for text in (self.view(), cli.sensors_text(self.snapshot, PLAIN)):
            for sensor in fixed:
                self.assertNotRegex(text, rf"{re.escape(sensor.label)}\s+16\.8")


class TestUsb(Case):

    def test_a_long_name_is_cut_and_never_touches_the_maker(self):
        long = UsbDevice(port="1-1", vendor="Yubico", product="YubiKey OTP+FIDO+CCID " * 3)
        snapshot = dataclasses.replace(self.snapshot, usb_devices=(
            long, UsbDevice(port="1-2", vendor="TP-Link", product="UB500 Adapter")))
        rows = [line for line in self.view(snapshot, ["devices"]).splitlines()
                if "Yubico" in line or "TP-Link" in line]
        self.assertEqual(len(rows), 2)
        makers = {row.index("Yubico") if "Yubico" in row else row.index("TP-Link")
                  for row in rows}
        self.assertEqual(len(makers), 1, rows)
        self.assertIn("…", rows[0])
        self.assertTrue(all(re.search(r"\S {2,}\S", row) for row in rows), rows)


class TestDockerBridges(Case):

    def test_those_down_in_one_line(self):
        bridges = tuple(NetworkInterface(name=f"br-{n:012x}", kind="puente", up=True,
                                         carrier=False) for n in range(20))
        snapshot = dataclasses.replace(self.snapshot, network=(
            *bridges, NetworkInterface(name="docker0", kind="puente", up=True)))
        network = self.view(snapshot, ["network"])
        self.assertNotIn("br-0000", network)
        self.assertIn(render_counted("cli.dump.bridges.alldown", 20), network)


def render_counted(key, n):
    from silux import render
    return render.counted(key, n)


class TestDisks(Case):

    def test_the_model_in_the_title_only_and_the_bus_when_it_adds(self):
        storage = self.view(only=["storage"])
        nvme = storage[storage.index("nvme0n1"):storage.index("nvme1n1")]
        self.assertNotIn(f"  {_('storage.col.model')} ", nvme)
        self.assertNotIn(f"  {_('storage.field.bus')} ", nvme)
        sata = storage[storage.index("sda"):]
        self.assertIn(f"  {_('storage.field.bus')} ", sata)


class TestPerCoreOnce(Case):

    def test_each_thread_in_per_core_not_again_in_sensors(self):
        snapshot = shared_snapshot(EQUIPOS / "7800x3d")
        sensors = self.view(snapshot)
        sensors = sensors[sensors.index("├─ " + _("nav.sensors")):]
        self.assertNotRegex(sensors, r"\n\s+CPU \d+\s")
        # Alone, or in --sensors, they are there.
        self.assertRegex(self.view(snapshot, ["sensors"]), r"\n\s+CPU 3\s")
        self.assertRegex(cli.sensors_text(snapshot, PLAIN), r"\n\s+CPU 3\s")


class TestAnonymous(unittest.TestCase):

    def _json(self, *argv):
        # A machine with a name of its own: the dumps come covered already.
        base = shared_snapshot(EQUIPOS / "7800x3d")
        named = dataclasses.replace(base, system=dataclasses.replace(
            base.system, hostname="portatil-de-ana"))
        collector = mock.MagicMock()
        collector.sample.return_value = collector.snapshot.return_value = named
        out = io.StringIO()
        with mock.patch.object(cli, "Collector", return_value=collector), \
                mock.patch.object(cli, "qt_can_start", return_value=False), \
                redirect_stdout(out), redirect_stderr(io.StringIO()):
            self.assertEqual(cli.main(list(argv)), 0)
        return json.loads(out.getvalue())

    def test_the_terminal_covers_what_identifies_the_machine(self):
        self.assertEqual(self._json("-j")["system"]["hostname"], "portatil-de-ana")
        covered = self._json("--anonymous", "-j")["system"]["hostname"]
        self.assertNotIn("ana", covered)

    def test_not_with_with_identifiers(self):
        code, _out, err = _run(["--anonymous", "--with-identifiers", "--get", "board.name"])
        self.assertEqual(code, 2)
        with i18n.speaking(i18n.TERMINAL):
            self.assertIn(_("cli.clash.identifiers"), err)

    def test_in_the_help_once_where_both_take_it(self):
        text = options.help_text()
        both = text[text.index(_("help.both")):]
        self.assertEqual(text.count("--anonymous "), 1)
        self.assertIn("--anonymous", both[:both.index("\n\n")])


class TestHelpWidth(unittest.TestCase):

    def _widest(self, columns):
        with mock.patch.dict(os.environ, {"COLUMNS": str(columns)}):
            return max(len(line) for line in options.help_text().splitlines())

    def test_as_wide_as_the_terminal_up_to_a_hundred(self):
        self.assertLessEqual(self._widest(80), 80)
        wide = self._widest(140)
        self.assertGreater(wide, 80)
        self.assertLessEqual(wide, options.HELP_MAX_WIDTH)


if __name__ == "__main__":
    unittest.main()
