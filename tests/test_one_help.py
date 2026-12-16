"""One help for the window and the terminal, read without Qt.

With a display, `--help` was the window's: it loaded Qt to say it, and said
nothing of most of the terminal. Without one, it was the terminal's. Now it
is the same text from every door (the AppImage, `silux`, `silux-gui`, the
modules): how to open the window, the terminal's options with their
one-letter forms, the testers' at the end, examples that each choose what
they say, and the exit codes.
"""

import contextlib
import io
import os
import pathlib
import subprocess
import sys
import unittest
from unittest import mock

from silux import cli, i18n, launch, options, render
from silux.i18n import _
from tests.test_equipos import EQUIPOS, shared_snapshot

ROOT = pathlib.Path(__file__).resolve().parent.parent
APPIMAGE = {"APPIMAGE": "/home/x/silux-x86_64.AppImage"}


def _help_from(parser) -> str:
    out = io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.suppress(SystemExit):
        parser.parse_args(["--help"])
    return out.getvalue()


class TestOneHelp(unittest.TestCase):

    def setUp(self):
        self.addCleanup(i18n.set_language, i18n.current())
        i18n.set_language(i18n.TERMINAL)

    def test_the_same_from_the_window_the_terminal_and_the_start(self):
        out = io.StringIO()
        with mock.patch.dict(os.environ, {"DISPLAY": ":0"}), contextlib.redirect_stdout(out):
            self.assertEqual(launch.main(["--help"]), 0)
        self.assertEqual(_help_from(cli.build_parser()), out.getvalue())
        self.assertEqual(_help_from(options.window_parser()), out.getvalue())
        for option in ("--screenshot", "--report", "--watch", "--cpu-test"):
            self.assertIn(option, out.getvalue())

    def test_the_window_the_terminal_and_the_testers_in_that_order(self):
        text = options.help_text()
        window, terminal, testers = (text.index(f"\n{_(key)}:\n")
                                     for key in ("help.window", "help.terminal", "help.testers"))
        examples = text.index(f"\n{_('cli.epilog.title')}\n")
        self.assertLess(window, terminal)
        self.assertLess(terminal, testers)
        self.assertLess(testers, examples)
        for option in ("--cpu-test", "--threads", "--duration", "--db-info",
                       "--samples", "--welcome"):
            self.assertLess(testers, text.index(f"  {option} "), option)
        for option in ("--report", "--json", "--only"):
            self.assertLess(terminal, text.index(option), option)
            self.assertLess(text.index(option), testers, option)

    def test_one_letter_forms_for_what_everyone_uses(self):
        text = options.help_text()
        for short, long in (("-r", "--report"), ("-s", "--sensors"), ("-j", "--json"),
                            ("-w", "--watch"), ("-h", "--help")):
            self.assertIn(f"{short}, {long}", text)
        args = cli.build_parser().parse_args(["-r", "-", "-j", "-s", "-w", "2"])
        self.assertEqual((args.report, args.json, args.sensors, args.watch), ("-", True, True, 2.0))

    def test_it_promises_on_screen_only_what_the_screen_shows(self):
        # It said «all the hardware» when the dump had four sections: what
        # the screen lacks is named from the lists themselves, and each
        # section it has does come out.
        flat = " ".join(options.help_text().split())
        missing = [s for s in cli.SECTIONS if s not in cli.DUMP_SECTIONS]
        self.assertEqual(missing, ["home", "benchmark"])
        self.assertIn(" ".join(_("cli.opt.only").format(
            sections=", ".join(cli.SECTIONS),
            missing=render.enumeration(missing)).split()), flat)
        # A laptop, which has a battery.
        snapshot = shared_snapshot(EQUIPOS / "i5-8350u")
        for section in cli.DUMP_SECTIONS:
            with self.subTest(section=section):
                self.assertTrue(cli.dump(snapshot, cli.Style(enabled=False), [section]).strip())

    def test_the_exit_codes_and_the_report_on_screen(self):
        flat = " ".join(options.help_text().split())
        self.assertIn(" ".join(_("help.exit").split()), flat)
        # `--report -` writes it to the screen, as a lone `--report` does.
        self.assertIn(" - ", f" {_('cli.opt.report').replace(',', ' ')} ")
        self.assertIn(" ".join(_("cli.opt.report").split()), flat)

    def test_in_the_appimage_every_example_says_what_it_opens(self):
        # One file for both: with no option it is the window, so the
        # terminal's examples each carry something that chooses it.
        with mock.patch.dict(os.environ, APPIMAGE):
            text = options.help_text()
        examples = text.split(_("cli.epilog.title") + "\n", 1)[1].split("\n\n", 1)[0]
        # A wrapped description goes on under its own, further in.
        rows = [line.split("   ")[0].split()[1:] for line in examples.splitlines()
                if not line.startswith("   ")]
        self.assertEqual(rows[0], [])
        for argv in rows[1:]:
            with self.subTest(argv=argv):
                self.assertTrue(options.sides(argv)[1], f"{argv} would open the window")

    def test_it_reads_in_80_columns(self):
        # argparse wraps the options by COLUMNS; the rest is ours, and an
        # AppImage can be renamed to something long.
        for name in ("silux-x86_64.AppImage", "silux-2026.12.18-x86_64-compat.AppImage"):
            with self.subTest(name=name), \
                    mock.patch.dict(os.environ, {"APPIMAGE": f"/x/{name}", "COLUMNS": "80"}):
                text = options.help_text()
            for line in text.splitlines():
                self.assertLessEqual(len(line), 80, line)

    def test_with_two_commands_each_says_what_it_opens(self):
        with mock.patch.dict(os.environ), mock.patch.object(sys, "argv", ["silux"]):
            os.environ.pop("APPIMAGE", None)
            text = options.help_text()
        self.assertIn("silux-gui [", text)
        self.assertIn("\n" + " " * len(_("cli.usage")) + "silux [", text)
        self.assertIn(" ".join(_("help.description.two").format(
            window="silux-gui", terminal="silux").split()), " ".join(text.split()))


class TestWithADisplay(unittest.TestCase):

    def test_help_loads_no_qt(self):
        code = ("import sys\n"
                "from silux import launch\n"
                "launch.main(['--help'])\n"
                "print('QT' if any(m.startswith('PySide6') for m in sys.modules) else 'NOQT')\n")
        env = {**os.environ, "DISPLAY": ":0"}
        env.pop("QT_QPA_PLATFORM", None)
        done = subprocess.run([sys.executable, "-c", code], cwd=ROOT, env=env,
                              capture_output=True, text=True, timeout=60)
        self.assertEqual(done.stdout.splitlines()[-1], "NOQT", done.stderr)
        self.assertIn("--screenshot", done.stdout)
        self.assertIn("--report", done.stdout)

    def test_a_one_letter_option_is_the_terminals(self):
        for argv in (["-j"], ["-sw"], ["-r", "-"], ["--cli"]):
            with self.subTest(argv=argv), mock.patch.dict(os.environ, {"DISPLAY": ":0"}), \
                    mock.patch("silux.cli.main", return_value=0) as terminal, \
                    mock.patch("silux.ui.app.main", return_value=0) as window:
                self.assertEqual(launch.main(argv), 0)
            terminal.assert_called_once_with(argv)
            window.assert_not_called()


class _Terminal(io.StringIO):
    def isatty(self):
        return True


class TestNoColor(unittest.TestCase):

    def _sensors(self, environ) -> str:
        collector = mock.MagicMock()
        collector.sample.side_effect = lambda: shared_snapshot(EQUIPOS / "7800x3d")
        collector.snapshot.side_effect = collector.sample.side_effect
        out = _Terminal()
        with mock.patch.dict(os.environ, environ), \
                mock.patch.object(cli, "Collector", return_value=collector), \
                contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(cli.main(["--sensors"]), 0)
        return out.getvalue()

    def test_no_color_in_the_environment_means_no_colours(self):
        with mock.patch.dict(os.environ):
            os.environ.pop("NO_COLOR", None)
            self.assertIn("\x1b[", self._sensors({}))
        self.assertNotIn("\x1b[", self._sensors({"NO_COLOR": "1"}))


if __name__ == "__main__":
    unittest.main()
