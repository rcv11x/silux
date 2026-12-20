"""The terminal's view, tried whole on a real machine: keys where names
should be, a long note where a row would do, readings nobody measures,
columns that touched, twenty Docker bridges, rows said twice, and no
--anonymous.
"""

import ast
import dataclasses
import io
import json
import os
import pathlib
import re
import unittest
from contextlib import redirect_stderr, redirect_stdout
from unittest import mock

from silux import cli, i18n, options, privacidad, render
from silux.i18n import _
from silux.model import Battery, Need, NetworkInterface, Note, UsbDevice
from tests.module_time import own_time
from tests.test_equipos import EQUIPOS, shared_snapshot
from tests.test_terminal_language import _run

PLAIN = cli.Style(enabled=False)
ROOT = pathlib.Path(__file__).resolve().parent.parent


class Case(unittest.TestCase):
    def setUp(self):
        self.addCleanup(i18n.set_language, i18n.current())
        i18n.set_language(i18n.TERMINAL)
        self.snapshot = shared_snapshot(EQUIPOS / "5800x3d-noviembre")

    def view(self, snapshot=None, only=None):
        return cli.dump(snapshot or self.snapshot, PLAIN, only)


class TestMissingData(Case):

    def test_by_the_datum_s_name_never_its_key(self):
        text = self.view()
        missing = text[text.index(_("cli.dump.missing")):]
        for note in self.snapshot.notes:
            with self.subTest(note=note.path):
                self.assertNotIn(f"• {note.path} ", missing)
                self.assertTrue(render.note_name(note))
                self.assertIn(f"• {render.note_name(note)} (", missing)
        # What had only the reason for a heading.
        missing = self.view(shared_snapshot(EQUIPOS / "ryzen7-5700x"))
        for name in ("Core power (this machine doesn't expose it)",
                     "Memory traffic (this version doesn't know it yet)"):
            self.assertIn(f"  • {name}\n", missing)

    def test_every_note_silux_can_write_has_its_name(self):
        """By the paths in the providers' code: a new note without a name
        fails here, and not on the machine it comes out on."""
        paths = set()
        for source in (ROOT / "silux" / "providers").glob("*.py"):
            for node in ast.walk(ast.parse(source.read_text(encoding="utf-8"))):
                if (isinstance(node, ast.Assign) and isinstance(node.value, ast.Constant)
                        and getattr(node.targets[0], "id", "") in ("provides", "DISCARDED_PATH")):
                    # A provider that fails leaves a note on what it provides.
                    paths.add(node.value.value)
                elif (isinstance(node, ast.Call) and node.args
                      and getattr(node.func, "attr", getattr(node.func, "id", "")) == "note"):
                    path = node.args[0]
                    if isinstance(path, ast.Constant):
                        paths.add(path.value)
                    elif isinstance(path, ast.JoinedStr):
                        paths.add("".join(part.value if isinstance(part, ast.Constant) else "0"
                                          for part in path.values))
        paths.discard("")
        self.assertIn("gpus.0.temp_c", paths)
        self.assertIn("system.kmod", paths)
        self.assertIn("batteries", paths)
        for path in sorted(paths):
            with self.subTest(path=path):
                name = render.note_name(Note(path=path, need=Need.ERROR, message=""))
                self.assertTrue(name)
                # Not a key, and no parentheses: the reason goes in some.
                self.assertNotRegex(name, r"missing\.|\(")

    def test_every_dump_s_notes_have_their_name(self):
        for dump in sorted(path for path in EQUIPOS.iterdir() if path.is_dir()):
            for note in shared_snapshot(dump).notes:
                with self.subTest(dump=dump.name, path=note.path):
                    self.assertTrue(render.note_name(note))

    def test_a_long_note_breaks_between_words_as_far_in_as_its_block(self):
        long = Note(path="spd", need=Need.HARDWARE, message="The driver " + "is loaded " * 30,
                    hint="It can be forced at boot (acpi_enforce_resources=lax). " * 4)
        snapshot = dataclasses.replace(self.snapshot, notes=(long,))
        for columns in (60, 80, 200):
            with self.subTest(columns=columns), \
                    mock.patch.dict(os.environ, {"COLUMNS": str(columns)}):
                text = self.view(snapshot)
                lines = text[text.index("• Memory SPD data"):].splitlines()[1:]
                self.assertGreater(len(lines), 4)
                for line in lines:
                    self.assertRegex(line, r"^    \S")
                    self.assertLess(len(line), min(columns, options.HELP_MAX_WIDTH))
                # No word cut in two, none lost.
                self.assertEqual(" ".join(lines).split(), (long.message + long.hint).split())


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

    # What points to one machine, each where the snapshot keeps it. The
    # addresses are the ones for documentation (RFC 5737, 3849 and 7042).
    HOST = "portatil-de-ana"
    MAC = "00:00:5e:00:53:a7"
    ADDRESSES = ("192.0.2.45", "192.0.2.1", "2001:db8::200:5eff:fe00:53a7")
    SERIALS = ("S4EWNX0R912345K", "BAT-7731-9920")

    def _json(self, *argv) -> str:
        # A machine with all of it: the dumps come covered already.
        base = shared_snapshot(EQUIPOS / "7800x3d")
        card = NetworkInterface("enp5s0", up=True, mac=self.MAC, ipv4=self.ADDRESSES[0],
                                gateway=self.ADDRESSES[1], ipv6=self.ADDRESSES[2:])
        real = dataclasses.replace(
            base, system=dataclasses.replace(base.system, hostname=self.HOST), network=(card,),
            disks=(dataclasses.replace(base.disks[0], serial=self.SERIALS[0]),),
            batteries=(Battery(name="BAT0", serial=self.SERIALS[1]),))
        collector = mock.MagicMock()
        collector.sample.return_value = collector.snapshot.return_value = real
        out = io.StringIO()
        with mock.patch.object(cli, "Collector", return_value=collector), \
                mock.patch.object(cli, "qt_can_start", return_value=False), \
                mock.patch.object(cli, "time",
                                  own_time(sleep=mock.Mock(side_effect=KeyboardInterrupt))), \
                redirect_stdout(out), redirect_stderr(io.StringIO()):
            self.assertEqual(cli.main(list(argv)), 0)
        # JSON all of it; with --watch, a line a turn.
        self.assertIn("system", json.loads(out.getvalue()))
        return out.getvalue()

    def test_the_json_covers_what_identifies_the_machine(self):
        for way in (("-j",), ("--watch", "--json")):
            whole, covered = self._json(*way), self._json("--anonymous", *way)
            for value in (self.HOST, self.MAC, *self.ADDRESSES, *self.SERIALS):
                with self.subTest(way=way, value=value):
                    # There without it, or this would see nothing.
                    self.assertIn(value, whole)
                    self.assertNotIn(value, covered)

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
