"""The failure log with Silux running: what the terminal says as the window
opens and closes, a real crash and what the next start does with it, two
windows at once, and that `--json`, `--get` and the report print what they did.

Each one in a process of its own, with its own data folder. The ones that
crash on purpose leave no core dump (`crashing_child.no_core_dump`).
"""

import json
import os
import pathlib
import signal
import subprocess
import sys
import tempfile
import time
import unittest

from silux import __version__

ROOT = pathlib.Path(__file__).resolve().parent.parent
# A window as `silux.ui.app` opens it, that does `what` once it is on screen.
WINDOW = """
import sys
from PySide6.QtCore import QLoggingCategory, QTimer, qCInfo, qCritical, qWarning
# PySide6 6.8 has no plain qInfo.
qInfo = lambda text: qCInfo(QLoggingCategory("default"), text)
from silux import launch
from silux.ui import app

def what(window):
{what}

build = app.build_app
def built(*args, **kwargs):
    made = build(*args, **kwargs)
    QTimer.singleShot({after}, lambda: what(made[1]))
    return made
app.build_app = built
sys.exit(launch.main({argv!r}))
"""


class Running(unittest.TestCase):

    def setUp(self):
        # After a crash it was once not empty as it went: what that window had
        # started can still be writing here.
        folder = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(folder.cleanup)
        self.home = pathlib.Path(folder.name)
        self.data = self.home / "data" / "silux"
        self.file = self.data / "silux.log"

    def env(self, **more):
        env = dict(os.environ, QT_QPA_PLATFORM="offscreen", PYTHONPATH=str(ROOT),
                   LANGUAGE="en", XDG_CONFIG_HOME=str(self.home / "config"),
                   XDG_DATA_HOME=str(self.home / "data"),
                   XDG_CACHE_HOME=str(self.home / "cache"), **more)
        # pytest's and the caller's: Silux leaves one already on alone.
        env.pop("PYTHONFAULTHANDLER", None)
        return env

    def window(self, what="window.close()", argv=(), after=300, **env):
        body = "".join(f"    {line}\n" for line in what.splitlines())
        code = WINDOW.format(what=body, argv=list(argv), after=after)
        return subprocess.run([sys.executable, "-c", code], cwd=self.home, env=self.env(**env),
                              capture_output=True, text=True, timeout=90)

    def cli(self, *argv, **env):
        return subprocess.run([sys.executable, "-m", "silux.cli", *argv], cwd=ROOT,
                              env=self.env(**env), capture_output=True, text=True, timeout=90)


class TestTheTerminal(Running):

    def test_one_line_and_nothing_more(self):
        done = self.window()
        self.assertEqual(done.returncode, 0, done.stderr[-2000:])
        self.assertEqual(done.stdout, "")
        self.assertEqual(done.stderr, f"Silux {__version__}\n")
        self.assertEqual([p.name for p in self.data.glob("crash-*")], [])
        self.assertIn(f"==== Silux {__version__}", self.file.read_text())
        self.assertIn(" / Qt ", self.file.read_text())

    def test_qts_messages(self):
        """Its noise nowhere, what is for programmers in the file, what is
        critical in both."""
        done = self.window('qInfo("an info")\nqWarning("a warning")\nqCritical("a critical one")\n'
                           'qWarning("Could not register app ID: App info not found")\n'
                           "window.close()")
        self.assertEqual(done.stdout, "")
        self.assertEqual(done.stderr, f"Silux {__version__}\nError: a critical one\n")
        written = self.file.read_text()
        self.assertIn("WARNING qt: a warning", written)
        self.assertIn("ERROR qt: a critical one", written)
        self.assertNotIn("an info", written)
        self.assertNotIn("register", written)

    def test_qts_warnings_in_the_terminal_with_verbose(self):
        done = self.window('qInfo("an info")\nqWarning("a warning")\nwindow.close()',
                           ["--verbose"])
        self.assertEqual(done.returncode, 0, done.stderr[-2000:])
        self.assertIn("\nWarning: a warning\n", done.stderr)
        self.assertIn("\nan info\n", done.stderr)
        self.assertIn("WARNING qt: a warning", self.file.read_text())

    def test_once_closed_qt_calls_no_python(self):
        """A message of Qt's as the interpreter ends would call into it: from
        the moment the window is gone, Qt says its things by itself."""
        code = ("from PySide6.QtCore import QTimer, qWarning\n"
                "from silux.ui import app\n"
                "build = app.build_app\n"
                "def built(*args, **kwargs):\n"
                "    made = build(*args, **kwargs)\n"
                "    QTimer.singleShot(300, made[1].close)\n"
                "    return made\n"
                "app.build_app = built\n"
                "app.main([])\n"
                "qWarning('said after closing')\n")
        done = subprocess.run([sys.executable, "-c", code], env=self.env(), capture_output=True,
                              text=True, timeout=90)
        self.assertEqual(done.returncode, 0, done.stderr[-2000:])
        self.assertIn("said after closing", done.stderr)
        self.assertNotIn("said after closing", self.file.read_text())

    def test_a_slot_that_breaks_is_one_line_and_verbose_all_of_it(self):
        done = self.window("window.close()\nraise KeyError('a slot')")
        self.assertEqual(done.returncode, 0)
        [_version, said] = done.stderr.splitlines()
        self.assertTrue(said.startswith("Error: Something went wrong in Silux "
                                        "(KeyError: 'a slot'). The details are in "), said)
        self.assertIn("KeyError: 'a slot'", self.file.read_text())
        self.assertIn("Traceback (most recent call last)", self.file.read_text())
        done = self.window("window.close()\nraise KeyError('a slot')", ["--verbose"])
        self.assertIn("Traceback (most recent call last)", done.stderr)
        self.assertIn("Python 3.", done.stderr)

    def test_a_window_that_cannot_even_be_made(self):
        code = ("import sys\nfrom unittest import mock\nfrom silux.ui import app\n"
                "app.MainWindow.__init__ = mock.Mock(side_effect=ValueError('no window'))\n"
                "app.main([])")
        done = subprocess.run([sys.executable, "-c", code], env=self.env(), capture_output=True,
                              text=True, timeout=90)
        self.assertEqual(done.returncode, 1)
        self.assertEqual(done.stderr.count("Traceback"), 1)
        self.assertIn("ERROR start: ValueError: no window", self.file.read_text())


CRASH = "from tests.crashing_child import falls\nfalls()"


class TestACrash(Running):

    def test_it_leaves_its_traceback_for_the_next_start(self):
        home = self.home / "home" / "somebody"
        home.mkdir(parents=True)
        done = self.window(CRASH, HOME=str(home))
        self.assertEqual(done.returncode, -signal.SIGSEGV, done.stderr[-2000:])
        [left] = self.data.glob("crash-*.txt")
        self.assertIn("Segmentation fault", left.read_text())
        self.assertEqual(left.stat().st_mode & 0o777, 0o600)

        done = self.window(HOME=str(home))
        self.assertEqual(list(self.data.glob("crash-*")), [])
        [_version, said] = done.stderr.splitlines()
        self.assertTrue(said.startswith("Error: Silux crashed last time. The details are in "))
        written = self.file.read_text()
        self.assertIn("ERROR crash: on 20", written)
        self.assertIn("Fatal Python error: Segmentation fault", written)
        # Where, and with nobody's folder: Silux's own code without its path.
        self.assertIn("in falls", written)
        self.assertIn('"silux/ui/app.py"', written)
        self.assertNotIn(str(ROOT), written)

        # Told once.
        self.assertEqual(self.window(HOME=str(home)).stderr, f"Silux {__version__}\n")
        self.assertEqual(self.file.read_text().count("Fatal Python error"), 1)

    def test_in_a_thread_of_qts(self):
        done = self.window(
            "from PySide6.QtCore import QThread\n"
            "from tests.crashing_child import falls\n"
            "class Falls(QThread):\n"
            "    def run(self):\n"
            "        falls()\n"
            "window.falling = Falls()\n"
            "window.falling.start()\n"
            "window.falling.wait()")
        self.assertEqual(done.returncode, -signal.SIGSEGV, done.stderr[-2000:])
        [left] = self.data.glob("crash-*.txt")
        text = left.read_text()
        self.assertIn("in falls", text)
        # The window's thread too: what it was doing.
        self.assertIn("in what", text)

    def test_qt_giving_up(self):
        """`qFatal` aborts: what it said and where it was."""
        done = self.window("from PySide6.QtCore import qFatal\n"
                           "from tests.crashing_child import no_core_dump\n"
                           "no_core_dump()\n"
                           'qFatal("cannot go on")')
        self.assertEqual(done.returncode, -signal.SIGABRT)
        # PySide says it its own way.
        self.assertRegex(done.stderr, r"\nError: .*(cannot go on|qFatal)")
        self.assertRegex(self.file.read_text(), r"FATAL qt: .*(cannot go on|qFatal)")
        self.window()
        self.assertIn("Fatal Python error: Aborted", self.file.read_text())

    def test_the_x11_server_gone_is_no_crash(self):
        """Qt says so and calls `exit`, with the readings' thread at work:
        that aborts. Here both by hand, as there is no X11 to take away."""
        done = self.window(
            "import ctypes\n"
            "from PySide6.QtCore import qWarning\n"
            "from tests.crashing_child import no_core_dump\n"
            "no_core_dump()\n"
            'qWarning("The X11 connection broke (error 1). Did the X11 server die?")\n'
            "ctypes.CDLL(None).exit(1)")
        self.assertEqual(done.returncode, 1, done.stderr[-2000:])
        self.assertIn("WARNING qt: The X11 connection broke", self.file.read_text())
        self.assertEqual(list(self.data.glob("crash-*")), [])
        self.assertEqual(self.window().stderr, f"Silux {__version__}\n")

    def test_two_windows_at_once(self):
        """The second one leaves the first one's file alone, and a crash of
        the first is still told by a third."""
        code = WINDOW.format(what="".join(f"    {line}\n" for line in CRASH.splitlines()),
                             argv=[], after=9000)
        first = subprocess.Popen([sys.executable, "-c", code], cwd=self.home, env=self.env(),
                                 stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        self.addCleanup(first.wait)
        self.addCleanup(first.kill)
        until = time.monotonic() + 30
        while not list(self.data.glob("crash-*.txt")) and time.monotonic() < until:
            time.sleep(0.1)
        [its] = self.data.glob("crash-*.txt")
        self.window()
        self.assertTrue(its.exists())
        self.assertEqual(first.wait(60), -signal.SIGSEGV)
        self.window()
        self.assertFalse(its.exists())
        self.assertIn("Fatal Python error: Segmentation fault", self.file.read_text())


class TestWhatTheTerminalPrints(Running):

    def test_json_and_get_say_only_what_they_did(self):
        done = self.cli("--json")
        self.assertEqual(done.returncode, 0, done.stderr[-2000:])
        self.assertEqual(done.stderr, "")
        json.loads(done.stdout)
        self.assertEqual(self.cli("--get", "cpu.sockets").stderr, "")
        # And with nothing wrong, not a file.
        self.assertFalse(self.data.exists())

    def test_what_breaks_is_told_as_always_and_kept(self):
        code = ("import sys\nfrom unittest import mock\nfrom silux import cli\n"
                "cli.json.dump = mock.Mock(side_effect=ValueError('no json'))\n"
                "cli.main(['--json'])")
        done = subprocess.run([sys.executable, "-c", code], env=self.env(), capture_output=True,
                              text=True, timeout=90)
        self.assertEqual(done.returncode, 1)
        self.assertTrue(done.stderr.startswith("Traceback (most recent call last)"), done.stderr)
        self.assertEqual(done.stderr.count("no json"), 1)
        self.assertIn("ERROR terminal: ValueError: no json", self.file.read_text())

    def test_whoever_reads_and_leaves_is_no_failure(self):
        shell = f'"{sys.executable}" -m silux.cli --json | head -c 1 >/dev/null'
        subprocess.run(["sh", "-c", shell], cwd=ROOT, env=self.env(), timeout=90,
                       stderr=subprocess.DEVNULL)
        self.assertFalse(self.file.exists())


if __name__ == "__main__":
    unittest.main()
