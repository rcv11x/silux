"""What Silux asks a Raspberry Pi's firmware: a closed list of questions, none
of which changes anything, and nothing else ever.

`ANSWERS` are a real Raspberry Pi 3 B+'s, as `vcgencmd` printed them on it
(the version's text cut short, and the clocks' numbers in brackets, which
nothing reads, MADE UP). The firmware here is a stand-in: it checks what is
sent as the kernel's driver does (vcio.c in raspberrypi/linux, rpi-6.18.y)
and answers those. That a real one answers Silux the same, only one can say.
The clocks it slows down to are MADE UP too.
"""

import ast
import os
import pathlib
import struct
import tempfile
import unittest
from unittest import mock

from silux import cli, render, sysroot, volcado
from silux.collector import Collector
from silux.i18n import _
from silux.model import SensorKind, to_jsonable
from silux.providers import pi_firmware
from tests import made_up_arm as made_up
from tests.test_equipos import EQUIPOS, shared_snapshot

CPUS = "sys/devices/system/cpu"
ANSWERS = {
    "get_throttled": "throttled=0x0",
    "measure_clock v3d": "frequency(46)=300000000",
    "measure_clock arm": "frequency(48)=1400146000",
    "measure_volts core": "volt=1.3688V", "measure_volts sdram_c": "volt=1.2500V",
    "measure_volts sdram_i": "volt=1.2500V", "measure_volts sdram_p": "volt=1.2250V",
    "get_mem arm": "arm=948M", "get_mem gpu": "gpu=76M",
    "version": "Sep 14 2026 14:50:41 \nCopyright (c) 2012 Broadcom\n"
               "version a86983925695 (clean) (release) (start)",
}
# What writes, tells who the board is, or is one of the list's with something
# after it: with a parameter, `get_throttled` forgets what it kept.
REFUSED = (
    "otp_dump", "get_throttled 0x1", "get_throttled 0", "get_throttled ", "display_power 0",
    "measure_clock arm ", "measure_clock arm 1", "measure_clock ARM", "measure_clock core",
    "measure_clock", "measure_volts", "get_config int", "commands",
    "set_logging level=1", "vcos version", "pmic_read_adc", "version\0otp_dump",
    "version\notp_dump", " version", "VERSION", "get_mem", "")


class FakeFirmware:
    """The device and what is behind it."""

    def __init__(self, answers=ANSWERS, fails: type | None = None):
        self.answers, self.fails = dict(answers), fails
        self.opened: list[str] = []
        self.asked: list[str] = []

    def open(self, path, flags, *more):
        self.opened.append(path)
        if self.fails:
            raise self.fails("no")
        assert flags & os.O_ACCMODE == os.O_RDONLY
        return 77

    def ioctl(self, device, request, message, mutate):
        # _IOWR(100, 0, char *), on 64 bits.
        assert (device, request, mutate) == (77, 0xC0086400, True)
        size, state, tag, room, length, error = struct.unpack_from("=6I", message)
        assert size == len(message) and state == 0
        assert tag == 0x00030080, "the only tag vcio_gencmd lets a question in with"
        assert 8 + 12 + room <= size - 4 and message[-4:] == b"\0\0\0\0"
        text = bytes(message[24:]).split(b"\0")[0].decode()
        self.asked.append(text)
        answer = self.answers[text].encode() + b"\0"
        struct.pack_into("=6I", message, 0, size, 0x80000000, tag, room, length, 0)
        message[24:24 + len(answer)] = answer
        return 0

    def installed(self, readable: bool = True):
        real_close = os.close
        return mock.patch.multiple(
            pi_firmware, fcntl=mock.Mock(ioctl=self.ioctl),
            os=mock.Mock(wraps=os, open=self.open, O_RDONLY=os.O_RDONLY, O_CLOEXEC=os.O_CLOEXEC,
                         R_OK=os.R_OK, access=lambda path, mode: readable,
                         close=lambda fd: None if fd == 77 else real_close(fd)))


def _snapshots(firmware: FakeFirmware, files: dict | None = None, times: int = 1,
               readable: bool = True) -> list:
    """Readings of a Raspberry Pi with this firmware: asked, not recorded. Only
    this provider's own view of where it runs is changed: the rest would read
    the machine the tests run on."""
    here = mock.Mock(wraps=sysroot, active=lambda: False,
                     recorded=lambda _space, _key, function, *args: function(*args))
    with made_up.mounted(files or made_up.raspberry_pi()), firmware.installed(readable), \
            mock.patch.object(pi_firmware, "sysroot", here):
        collector = Collector()
        try:
            return [collector.snapshot() for _n in range(times)]
        finally:
            collector.close()


class TestOnlyTheList(unittest.TestCase):

    def test_exactly_these(self):
        self.assertEqual(pi_firmware.QUESTIONS, frozenset(ANSWERS))

    def test_anything_else_is_refused_before_the_device_is_opened(self):
        firmware = FakeFirmware()
        with firmware.installed():
            for question in REFUSED:
                with self.subTest(question), self.assertRaises(pi_firmware.NotAQuestion):
                    pi_firmware.ask(question)
        self.assertEqual((firmware.opened, firmware.asked), ([], []))

    def test_each_one_goes_as_it_is_and_through_the_restricted_device(self):
        firmware = FakeFirmware()
        with firmware.installed():
            for question, answer in ANSWERS.items():
                self.assertEqual(pi_firmware.ask(question), answer.strip())
        self.assertEqual(firmware.asked, list(ANSWERS))
        self.assertEqual(set(firmware.opened), {"/dev/vcio_gencmd"})

    def test_there_is_one_way_to_it(self):
        """One `open`, one `ioctl` and the check before both, in the whole of
        Silux; and nobody runs vcgencmd."""
        source = pathlib.Path(pi_firmware.__file__).read_text()
        calls = [ast.unparse(node.func) for node in ast.walk(ast.parse(source))
                 if isinstance(node, ast.Call)]
        self.assertEqual((calls.count("os.open"), calls.count("fcntl.ioctl")), (1, 1))
        for word in ("subprocess", "Popen", "os.system", "pkexec"):
            self.assertNotIn(word, source)
        package = pathlib.Path(pi_firmware.__file__).resolve().parent.parent
        for path in package.rglob("*.py"):
            text = path.read_text()
            if path.name != "pi_firmware.py":
                self.assertNotIn("/dev/vcio", text, path)
            strings = {node.value for node in ast.walk(ast.parse(text))
                       if isinstance(node, ast.Constant) and isinstance(node.value, str)}
            self.assertNotIn("vcgencmd", strings, path)
            self.assertNotIn("/dev/vcio", strings, path)


class TestWhatItSays(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.firmware = FakeFirmware()
        cls.snapshot, = _snapshots(cls.firmware)

    def test_the_same_as_vcgencmd(self):
        self.assertEqual(self.snapshot.cpu.types[0].vendor, "ARM")      # the made-up board's
        said = self.snapshot.pi_firmware
        self.assertEqual((said.arm_bytes, said.gpu_bytes), (948 << 20, 76 << 20))
        self.assertEqual((said.now, said.since_boot), ((), ()))
        volts = {s.key: s.value for s in self.snapshot.sensors if s.kind is SensorKind.VOLTAGE}
        self.assertEqual(volts, {
            "pi-firmware/core": 1.3688, "pi-firmware/sdram_c": 1.25,
            "pi-firmware/sdram_i": 1.25, "pi-firmware/sdram_p": 1.225})
        self.assertEqual(self.snapshot.gpus[0].clocks.core_hz, 300_000_000)
        board = self.snapshot.board
        self.assertEqual((board.bios_version, render.bios_date(board.bios_date)),
                         ("a86983925695", "2026-09-14"))

    def test_the_memory_on_the_board_by_its_revision(self):
        """a020d3: 1 GB, as Raspberry Pi's documentation reads it."""
        self.assertEqual(self.snapshot.installed_memory_bytes, 1 << 30)
        for code, size in (("a02082", 1 << 30), ("c03111", 4 << 30), ("d04170", 8 << 30),
                           ("9000c1", 512 << 20), ("f04170", None),       # «other»
                           ("0010", None), ("", None)):                   # the old codes
            with self.subTest(code):
                self.assertEqual(pi_firmware.installed_bytes(f"Revision\t: {code}\n"), size)

    def test_past_1_gb_not_the_part_it_doesnt_count(self):
        files = made_up.raspberry_pi()
        files["proc/cpuinfo"] = files["proc/cpuinfo"].replace("a020d3", "c03111")
        said = _snapshots(FakeFirmware(), files)[0].pi_firmware
        self.assertEqual((said.arm_bytes, said.gpu_bytes), (None, 76 << 20))


class TestSlowingDown(unittest.TestCase):

    def _rows(self, bits: str) -> dict:
        answers = {**ANSWERS, "get_throttled": f"throttled={bits}"}
        snapshot, = _snapshots(FakeFirmware(answers))
        return {key: value for key, (value, _tip)
                in render.pi_firmware_brake(snapshot.pi_firmware)}

    def test_now_and_since_it_started(self):
        rows = self._rows("0x50005")
        why = render.enumeration([_("pi.brake.undervoltage"), _("pi.brake.throttled")],
                                 "list.and")
        self.assertEqual(rows, {"cpu.heat.firmware": _("pi.brake.yes").format(why=why),
                                "cpu.heat.firmware.boot": why})

    def test_only_before(self):
        self.assertEqual(self._rows("0x80000"), {
            "cpu.heat.firmware": _("pi.brake.no"),
            "cpu.heat.firmware.boot": _("pi.brake.hot")})

    def test_nothing_isnt_said_to_have_never_happened(self):
        """The kernel's driver makes it forget."""
        self.assertEqual(self._rows("0x0")["cpu.heat.firmware.boot"], _("pi.brake.none"))


class TestTheChipsVoltage(unittest.TestCase):
    """On the CPU page and in the terminal it is the whole chip's, said so,
    and the cores' isn't one more datum that can't be read."""

    def _said(self, snapshot) -> tuple[str, str]:
        from silux.ui import full_report
        from tests import qt

        qt.app()
        page = full_report.build(snapshot).split(f"\n## {_('nav.cpu')}\n")[1].split("\n## ")[0]
        return page, cli.dump(snapshot, cli.Style(False))

    def _unread(self, snapshot) -> set[str]:
        return {note.path for note in snapshot.notes_for("cpu")}

    def test_its_row_and_no_reason_for_a_missing_one(self):
        snapshot, = _snapshots(FakeFirmware())
        cpu = snapshot.cpu.types[0]
        self.assertEqual((cpu.chip_voltage_v, cpu.voltage_v), (1.3688, None))
        self.assertNotIn("cpu.voltage_v", self._unread(snapshot))
        page, terminal = self._said(snapshot)
        for text in (page, terminal):
            self.assertRegex(text, rf"{_('cpu.field.voltage.chip')}\W+1\.369 V")
            self.assertNotIn(_("prov.msr.nox86"), text)

    def test_the_kernels_where_it_gives_them(self):
        """Linux 7.4's driver has the same four, by the firmware's names
        (raspberrypi-hwmon.c): one is enough, and it isn't asked twice."""
        hwmon = f"{made_up.SOC}/soc:firmware/raspberrypi-hwmon/hwmon/hwmon1"
        files = {**made_up.raspberry_pi(),
                 f"{hwmon}/in1_label": "core\n", f"{hwmon}/in1_input": "1363\n",
                 f"{hwmon}/in2_label": "sdram_c\n", f"{hwmon}/in2_input": "1250\n"}
        for readable in (True, False):
            with self.subTest(readable):
                firmware = FakeFirmware()
                snapshot, = _snapshots(firmware, files, readable=readable)
                self.assertEqual(snapshot.cpu.types[0].chip_voltage_v, 1.363)
                self.assertNotIn("measure_volts core", firmware.asked)
                self.assertNotIn("cpu.voltage_v", self._unread(snapshot))

    def test_without_it_the_reason_stays(self):
        snapshot, = _snapshots(FakeFirmware(), readable=False)
        self.assertIsNone(snapshot.cpu.types[0].chip_voltage_v)
        self.assertIn("cpu.voltage_v", self._unread(snapshot))
        page, terminal = self._said(snapshot)
        for text in (page, terminal):
            self.assertNotIn(_("cpu.field.voltage.chip"), text)
        self.assertIn(_("prov.msr.nox86"), page)

    def test_an_x86_has_no_such_row(self):
        snapshot = shared_snapshot(EQUIPOS / "5800x3d")
        self.assertNotIn("chip_voltage_v", to_jsonable(snapshot.cpu.types[0]))
        for text in self._said(snapshot):
            self.assertNotIn(_("cpu.field.voltage.chip"), text)


class TestTheRealClock(unittest.TestCase):
    """The kernel gives the clock it last asked the firmware for, and the
    firmware lowers it without telling: which one is real is said.

    The cases: both the same but for the firmware's own rounding; lower, by
    the heat, and higher; the kernel asking for another meanwhile, or since;
    a kernel that measures it itself (a Raspberry Pi 5's cores can), or has
    no frequency driver; and an answer that is no figure."""

    def _files(self, scaling_cur_freq: int, **more: int) -> dict:
        return {**made_up.raspberry_pi(),
                **{f"{CPUS}/cpu{cpu}/cpufreq/{name}": f"{khz}\n" for cpu in range(4)
                   for name, khz in {"scaling_cur_freq": scaling_cur_freq, **more}.items()}}

    def _clocks(self, hz: int, files: dict):
        self.snapshot, = _snapshots(
            FakeFirmware({**ANSWERS, "measure_clock arm": f"frequency(48)={hz}"}), files)
        return self.snapshot.cpu.types[0].clocks

    def _said(self, clocks) -> str:
        return render.measured_clock(clocks)[0]

    def test_the_same_but_for_the_firmwares_rounding(self):
        clocks = self._clocks(1_400_146_000, self._files(1_400_000))
        self.assertEqual((clocks.measured_hz, clocks.asked_hz), (1_400_146_000, None))
        self.assertEqual((self._said(clocks), clocks.current_hz), ("1.40 GHz", 1_400_000_000))

    def test_slowed_down_the_real_one_is_the_measured(self):
        clocks = self._clocks(1_200_126_000, self._files(1_400_000))
        self.assertEqual((clocks.measured_hz, clocks.asked_hz, clocks.current_hz),
                         (1_200_126_000, 1_400_000_000, 1_200_126_000))
        self.assertEqual(self._said(clocks), _("cpu.clock.measured.real").format(
            clock="1.20 GHz", asked="1.40 GHz"))

    def test_also_when_it_runs_faster(self):
        clocks = self._clocks(1_000_000_000, self._files(600_000))
        self.assertEqual((clocks.asked_hz, clocks.current_hz), (600_000_000, 1_000_000_000))

    def test_nothing_is_compared_with_a_clock_that_was_changing(self):
        """Asked for 600 MHz before the question and 1.4 GHz after it."""
        with mock.patch.object(pi_firmware, "_asked_khz", side_effect=[600_000, 1_400_000]):
            clocks = self._clocks(1_400_146_000, self._files(600_000))
        self.assertEqual((clocks.measured_hz, clocks.asked_hz, clocks.current_hz),
                         (1_400_146_000, None, 600_000_000))

    def test_nor_with_one_asked_for_since(self):
        """Between two questions the kernel's clock goes on being read."""
        with mock.patch.object(pi_firmware, "_asked_khz", return_value=1_400_000):
            clocks = self._clocks(1_200_126_000, self._files(600_000))
        self.assertEqual((clocks.asked_hz, clocks.current_hz), (None, 600_000_000))

    def test_nor_where_the_kernel_measures_it(self):
        """Two measures taken a moment apart: neither is what was asked for,
        even when the kernel's is that very figure."""
        for average in (1_700_000, 2_400_000):
            with self.subTest(average):
                clocks = self._clocks(1_500_000_000,
                                      self._files(2_400_000, cpuinfo_avg_freq=average))
                self.assertEqual((clocks.measured_hz, clocks.asked_hz, clocks.current_hz),
                                 (1_500_000_000, None, average * 1000))

    def test_without_a_frequency_driver_only_the_measured(self):
        files = {name: text for name, text in made_up.raspberry_pi().items()
                 if "/cpufreq/" not in name}
        clocks = self._clocks(1_200_126_000, files)
        self.assertEqual((clocks.measured_hz, clocks.asked_hz), (1_200_126_000, None))

    def test_no_figure_no_row(self):
        for answer in ("frequency(48)=0", "error=2 error_msg=\"Invalid arguments\"", ""):
            with self.subTest(answer):
                snapshot, = _snapshots(FakeFirmware({**ANSWERS, "measure_clock arm": answer}),
                                       self._files(1_400_000))
                clocks = snapshot.cpu.types[0].clocks
                self.assertEqual((clocks.measured_hz, clocks.asked_hz), (None, None))
                self.assertIsNone(render.measured_clock(clocks))

    def test_between_two_questions_it_goes_on_being_the_real_one(self):
        """The kernel's is read twice as often as the firmware is asked."""
        firmware = FakeFirmware({**ANSWERS, "measure_clock arm": "frequency(48)=1200126000"})
        snapshots = _snapshots(firmware, self._files(1_400_000), times=2)
        self.assertEqual(firmware.asked.count("measure_clock arm"), 1)
        self.assertEqual([s.cpu.types[0].clocks.current_hz for s in snapshots],
                         [1_200_126_000] * 2)

    def test_everywhere_it_is_seen(self):
        """The kernel's is left only in the row that says whose it is."""
        from silux.ui import full_report
        from tests import qt

        qt.app()
        clocks = self._clocks(1_200_126_000, self._files(1_300_000))
        said = self._said(clocks)
        text = full_report.build(self.snapshot)
        pages = {key: text.split(f"\n## {_(key)}\n")[1].split("\n## ")[0]
                 for key in ("nav.home", "nav.cpu", "nav.sensors")}
        terminal = cli.dump(self.snapshot, cli.Style(False))
        for page in (pages["nav.cpu"], terminal):
            self.assertIn(said, page)
            self.assertNotIn("1.30 GHz", page.replace(said, ""))
        self.assertIn("1.20 GHz", pages["nav.home"])
        self.assertNotIn("1.30 GHz", pages["nav.home"])
        clocks_seen = {s.value for s in self.snapshot.sensors if s.key.startswith("clock/cpu")}
        self.assertEqual(clocks_seen, {1200.1})
        self.assertIn("1200", pages["nav.sensors"])
        as_json = to_jsonable(self.snapshot)["cpu"]["types"][0]["clocks"]
        self.assertEqual((as_json["current_hz"], as_json["measured_hz"], as_json["asked_hz"]),
                         (1_200_126_000, 1_200_126_000, 1_300_000_000))

    def test_an_x86_has_no_such_row(self):
        snapshot = shared_snapshot(EQUIPOS / "5800x3d")
        clocks = snapshot.cpu.types[0].clocks
        self.assertIsNone(render.measured_clock(clocks))
        self.assertFalse({"measured_hz", "asked_hz"} & set(to_jsonable(clocks)))
        self.assertNotIn(_("cli.dump.measured"), cli.dump(snapshot, cli.Style(False)))


class TestWhenItCant(unittest.TestCase):

    def _says_nothing(self, snapshot):
        self.assertIsNone(snapshot.pi_firmware.now)
        self.assertIsNone(snapshot.pi_firmware.gpu_bytes)
        self.assertIsNone(snapshot.gpus[0].clocks.core_hz)
        self.assertFalse([s for s in snapshot.sensors if s.chip == "pi-firmware"])
        self.assertFalse([n for n in snapshot.notes if "firmware" in n.path])
        # The memory's size is the kernel's word.
        self.assertEqual(snapshot.installed_memory_bytes, 1 << 30)

    def test_without_permission_it_isnt_even_tried(self):
        firmware = FakeFirmware()
        for snapshot in _snapshots(firmware, times=2, readable=False):
            self._says_nothing(snapshot)
        self.assertEqual(firmware.opened, [])

    def test_a_failure_and_it_isnt_asked_again(self):
        firmware = FakeFirmware(fails=OSError)
        for snapshot in _snapshots(firmware, times=3):
            self._says_nothing(snapshot)
        self.assertEqual(len(firmware.opened), 1)

    def test_an_answer_of_another_shape_is_no_figure(self):
        answers = dict.fromkeys(ANSWERS, "error=1 error_msg=\"Command not registered\"")
        self._says_nothing(_snapshots(FakeFirmware(answers))[0])

    def test_only_a_raspberry_pi(self):
        firmware = FakeFirmware()
        snapshot, = _snapshots(firmware, made_up.le_potato())
        self.assertIsNone(snapshot.pi_firmware)
        self.assertEqual(firmware.opened, [])

    def test_an_x86_has_none_of_it(self):
        snapshot = shared_snapshot(EQUIPOS / "5800x3d")
        self.assertIsNone(snapshot.pi_firmware)
        self.assertNotIn("pi_firmware", to_jsonable(snapshot))


class TestHowOften(unittest.TestCase):

    def test_what_changes_every_two_seconds_and_the_rest_once(self):
        firmware = FakeFirmware()
        # Its own clock, not every provider's: a second apart, then two more.
        clock = mock.Mock(monotonic=mock.Mock(side_effect=[100.0, 100.0, 101.0, 102.5, 102.5]))
        with mock.patch.object(pi_firmware, "time", clock):
            _snapshots(firmware, times=3)
        self.assertEqual([firmware.asked.count(q) for q in ("version", "get_throttled")], [1, 2])


class TestWhereItIsSeen(unittest.TestCase):

    def test_on_its_pages_and_in_the_terminal(self):
        from silux.ui import full_report
        from tests import qt

        qt.app()
        snapshot, = _snapshots(FakeFirmware())
        text = full_report.build(snapshot)

        def section(key: str) -> str:
            return text.split(f"\n## {_(key)}\n")[1].split("\n## ")[0]

        self.assertIn(_("pi.brake.none"), section("nav.cpu"))
        self.assertIn("76 MiB", section("nav.memory").splitlines()[1])
        self.assertIn("1 GiB", section("nav.memory").splitlines()[1])
        self.assertIn("300 MHz", section("nav.graphics"))
        self.assertIn("a86983925695", section("nav.board"))
        self.assertNotIn(_("prov.devicetree.nodmi.hint"), section("nav.board"))
        self.assertIn("1.369", section("nav.sensors"))
        terminal = cli.dump(snapshot, cli.Style(False))
        for said in (_("cli.dump.slowed"), _("cli.dump.slowed.boot"), "a86983925695", "76 MiB"):
            self.assertIn(said, terminal)

    def test_a_dump_keeps_the_answers(self):
        firmware = FakeFirmware()
        with made_up.mounted(made_up.raspberry_pi()) as root, tempfile.TemporaryDirectory() as tmp:
            recorded = pathlib.Path(root, "grabado.json")
            self.assertFalse(sysroot.recorded_keys("pifirmware"), recorded)
            with firmware.installed():
                answers = {question: pi_firmware._to_keep(question) for question in ANSWERS}
            with mock.patch.dict(sysroot._recorded(), {"pifirmware": answers}):
                folder = volcado.dump("made-up", pathlib.Path(tmp), own={})
            with volcado.mounted(folder):
                collector = Collector()
                self.addCleanup(collector.close)
                snapshot = collector.snapshot()
        self.assertEqual(snapshot.pi_firmware.gpu_bytes, 76 << 20)
        self.assertEqual(snapshot.board.bios_version, "a86983925695")


if __name__ == "__main__":
    unittest.main()
