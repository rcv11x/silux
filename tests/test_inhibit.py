"""Keeping the machine awake while a test runs: what is asked of logind and
of the screen saver, and that letting go lets go of all of it. The buses
are stand-ins that answer as the real ones do; the real ones aren't in the
CI."""

import os
import subprocess
import sys
import unittest
import unittest.mock

from silux import inhibit
from tests import private_bus
from tests.qt import app


class Reply:
    """A D-Bus reply as QtDBus gives it."""

    def __init__(self, arguments=(), error: bool = False):
        from PySide6.QtDBus import QDBusMessage

        self._arguments = list(arguments)
        kind = QDBusMessage.MessageType
        self._type = kind.ErrorMessage if error else kind.ReplyMessage

    def type(self):
        return self._type

    def arguments(self):
        return self._arguments


def handle(fd: int):
    """logind's answer: a descriptor, which the reply closes when it goes."""
    from PySide6.QtDBus import QDBusUnixFileDescriptor

    return QDBusUnixFileDescriptor(fd)


def borrowed(fd: int):
    """The same as PySide gave it until 6.8.2: a wrapper that owns nothing.
    There, what it pointed at was already gone; here nobody frees it."""
    import shiboken6
    from PySide6.QtDBus import QDBusUnixFileDescriptor

    owner = handle(fd)
    address = shiboken6.getCppPointer(owner)[0]
    shiboken6.invalidate(owner)
    return shiboken6.wrapInstance(address, QDBusUnixFileDescriptor)


# Silux's own ask, in a process that can be lost: what it held and how, and
# whether it let go.
ASK = """
import faulthandler, sys
faulthandler.enable()
from PySide6.QtCore import QCoreApplication
app = QCoreApplication([])
from silux import inhibit
class Program:
    terminate = lambda self: print("ended", flush=True)
    wait = lambda self, timeout=None: 0
inhibition = inhibit.Inhibition(spawn=lambda why: None, spawn_logind=lambda why: Program())
print(*inhibition.hold("A test is running"), flush=True)
print("descriptor" if inhibition._fd is not None else "program", flush=True)
sys.stdin.readline()
inhibition.release()
print("released", *inhibition.held, flush=True)
sys.stdin.readline()
"""


class Interface:
    def __init__(self, answer, calls: list):
        self._answer, self._calls = answer, calls

    def isValid(self) -> bool:  # noqa: N802
        return self._answer is not None

    def call(self, method, *args):
        self._calls.append((method, args))
        return self._answer


class Buses:
    def __init__(self, system, session):
        self.answers = {"system": system, "session": session}
        self.calls: dict[str, list] = {"system": [], "session": []}
        self.closed = 0

    def interface(self, bus, target):
        self.target = getattr(self, "target", {})
        self.target[bus] = target
        return Interface(self.answers[bus], self.calls[bus])

    def close_session(self) -> None:
        self.closed += 1


def nothing(_why: str):
    """GNOME's program, not installed: nothing is started."""
    return None


class TestTheInhibition(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        app()

    def pipe(self) -> int:
        read, write = os.pipe()
        self.addCleanup(os.close, read)
        self.addCleanup(os.close, write)
        return read

    @staticmethod
    def is_open(fd: int) -> bool:
        try:
            os.fstat(fd)
        except OSError:
            return False
        return True

    def test_it_asks_logind_and_the_screen_saver_and_lets_go_of_both(self):
        buses = Buses(Reply([handle(self.pipe())]), Reply([4242]))
        inhibition = inhibit.Inhibition(lambda: buses, nothing, nothing)
        self.assertEqual(inhibition.hold("A test is running"), ("sleep", "screen"))
        self.assertEqual(buses.target, {"system": inhibit.LOGIND, "session": inhibit.SCREEN_SAVER})
        self.assertEqual(buses.calls["system"],
                         [("Inhibit", ("sleep:idle", "Silux", "A test is running", "block"))])
        self.assertEqual(buses.calls["session"], [("Inhibit", ("Silux", "A test is running"))])
        # The descriptor that holds logind's is its own, open while held.
        held = inhibition._fd
        self.assertTrue(self.is_open(held))
        inhibition.release()
        self.assertFalse(self.is_open(held))
        # The screen saver's goes with the connection it was asked on.
        self.assertEqual((buses.closed, inhibition.held), (1, ()))
        inhibition.release()
        self.assertEqual(buses.closed, 1)

    def test_what_nobody_answers_isnt_held_and_nothing_breaks(self):
        buses = Buses(None, Reply(error=True))
        inhibition = inhibit.Inhibition(lambda: buses, nothing)
        self.assertEqual(inhibition.hold("A test is running"), ())
        # The connection asked for nothing is closed straight away.
        self.assertEqual(buses.closed, 1)
        inhibition.release()
        self.assertEqual(buses.closed, 1)

    def test_holding_again_lets_go_of_what_it_held(self):
        buses = Buses(Reply([handle(self.pipe())]), Reply([1]))
        inhibition = inhibit.Inhibition(lambda: buses, nothing, nothing)
        with unittest.mock.patch("os.close", wraps=os.close) as close:
            inhibition.hold("one")
            first = inhibition._fd
            inhibition.hold("two")
        # The first descriptor went before the second ask.
        close.assert_any_call(first)
        self.assertEqual(buses.closed, 1)
        self.assertEqual(len(buses.calls["system"]), 2)
        inhibition.release()

    def test_a_descriptor_pyside_doesnt_own_isnt_read(self):
        """Until PySide 6.8.2 it points at memory already freed, and reading
        it closed Silux as the test began (a Raspberry Pi 3 B+, December
        2026). systemd's own program asks then, and holds it as long."""
        process, asked = unittest.mock.Mock(), []
        buses = Buses(Reply([borrowed(self.pipe())]), Reply(error=True))
        inhibition = inhibit.Inhibition(lambda: buses, nothing,
                                        lambda why: asked.append(why) or process)
        with unittest.mock.patch("os.dup", side_effect=AssertionError("read")):
            self.assertEqual(inhibition.hold("A test is running"), ("sleep",))
        self.assertEqual(asked, ["A test is running"])
        inhibition.release()
        process.terminate.assert_called_once_with()
        self.assertEqual(inhibition.held, ())

    def test_over_a_real_bus_with_the_pyside_there_is(self):
        """The answer as it comes through QtDBus, which no stand-in gives:
        the descriptor stays open while it is held, and no longer."""
        import PySide6

        by_program = tuple(map(int, PySide6.__version__.split(".")[:3])) < (6, 8, 2)
        with private_bus.running() as bus:
            process = subprocess.Popen(
                [sys.executable, "-c", ASK], text=True, stdin=subprocess.PIPE,
                stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                env=dict(os.environ, DBUS_SYSTEM_BUS_ADDRESS=bus.address,
                         DBUS_SESSION_BUS_ADDRESS="unix:path=/nowhere"))
            said = [process.stdout.readline().strip() for _line in range(2)]
            self.assertIn("Inhibit", bus.asked)
            os.close(os.dup(bus._writing))
            out, errors = process.communicate("\n\n", timeout=30)
        self.assertEqual(process.returncode, 0, errors)
        self.assertEqual(said, ["sleep", "program" if by_program else "descriptor"], errors)
        self.assertEqual(out.split(), ["ended", "released"] if by_program else ["released"])

    def test_systemd_s_program_asks_for_the_same(self):
        with unittest.mock.patch("silux.system_deps.program_path", side_effect="/bin/{}".format), \
                unittest.mock.patch("subprocess.Popen") as popen:
            inhibit.spawn_logind_inhibit("A test is running")
        self.assertEqual(popen.call_args.args[0][-7:], [
            "/bin/systemd-inhibit", "--what=sleep:idle", "--who=Silux", "--why=A test is running",
            "--mode=block", "/bin/sleep", "infinity"])
        # Without it, or without what it runs meanwhile, nothing is started.
        for missing in ("systemd-inhibit", "sleep"):
            with unittest.mock.patch("silux.system_deps.program_path",
                                     side_effect=lambda name: None if name == missing else name), \
                    unittest.mock.patch("subprocess.Popen") as popen:
                self.assertIsNone(inhibit.spawn_logind_inhibit("A test is running"))
            popen.assert_not_called()

    def test_without_qtdbus_it_holds_nothing(self):
        def missing():
            raise ImportError("no QtDBus")

        inhibition = inhibit.Inhibition(missing, nothing)
        self.assertEqual(inhibition.hold("A test is running"), ())
        inhibition.release()

    def test_on_gnome_its_own_program_holds_it_while_the_test_runs(self):
        process = unittest.mock.Mock()
        asked = []
        buses = Buses(None, None)
        inhibition = inhibit.Inhibition(lambda: buses, lambda why: asked.append(why) or process)
        self.assertEqual(inhibition.hold("A test is running"), ("gnome",))
        self.assertEqual(asked, ["A test is running"])
        process.terminate.assert_not_called()
        inhibition.release()
        process.terminate.assert_called_once_with()
        self.assertEqual(inhibition.held, ())

    def test_without_gnome_session_inhibit_it_starts_nothing(self):
        with unittest.mock.patch("silux.system_deps.program_path", return_value=None), \
                unittest.mock.patch("subprocess.Popen") as popen:
            self.assertIsNone(inhibit.spawn_gnome_inhibit("A test is running"))
        popen.assert_not_called()

    def test_what_it_starts_dies_with_silux_and_has_the_system_s_environment(self):
        import json
        import subprocess
        import sys

        probe = ("import ctypes, os\n"
                 "signal = ctypes.c_int()\n"
                 "ctypes.CDLL(None).prctl(2, ctypes.byref(signal), 0, 0, 0)  # PR_GET_PDEATHSIG\n"
                 "print(signal.value, os.environ.get('SILUX_PROBE'), 'PYTHONPATH' in os.environ)\n")
        done = subprocess.run([sys.executable, "-c", inhibit.LAUNCH,
                               json.dumps({"SILUX_PROBE": "system"}), sys.executable, "-c", probe],
                              capture_output=True, text=True, timeout=60,
                              env=dict(os.environ, PYTHONPATH="/nowhere"))
        self.assertEqual(done.stdout.split(), ["15", "system", "False"], done.stderr)


if __name__ == "__main__":
    unittest.main()
