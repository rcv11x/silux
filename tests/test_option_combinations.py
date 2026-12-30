"""Options that make no sense together are an error that says why, before
anything is read or asked for.

There was no check: the terminal chose by order and kept quiet about the
rest. `--watch` ate `--json` and `--report`, `--sensors` ate `--report`, and
`--short` without `--report` did nothing.
"""

import io
import unittest
from contextlib import redirect_stderr
from unittest import mock

from silux import cli, options
from tests.module_time import own_time
from tests.test_terminal_language import _run

# What doesn't go together, and a word the error has to say.
REFUSED = (
    (["--report", "-", "--json"], "--json"),
    (["--report", "-", "--sensors"], "--sensors"),
    (["--report", "-", "--watch"], "--watch"),
    (["--json", "--sensors"], "--sensors"),
    (["--get", "board.name", "--json"], "--json"),
    (["--get", "board.name", "--report", "-"], "--report"),
    (["--cpu-test", "render", "--json", "--only", "cpu"], "--only"),
    (["--cpu-test", "render", "--sensors"], "--sensors"),
    (["--db-info", "--json"], "--json"),
    (["--short"], "--report"),
    (["--json", "--short"], "--report"),
    (["--without-permissions"], "--report"),
    (["--with-identifiers"], "--get"),
    (["--json", "--with-identifiers"], "--get"),
    (["--sensors", "--only", "cpu"], "--sensors"),
    (["--get", "board.name", "--only", "cpu"], "--get"),
    (["--threads", "one"], "--cpu-test"),
    (["--duration", "5"], "--cpu-test"),
)


class TestTheTerminalsCombinations(unittest.TestCase):

    def test_what_doesnt_go_together_is_an_error_that_says_why(self):
        for argv, named in REFUSED:
            # Without the check, --watch would loop for ever.
            with self.subTest(argv=argv), \
                    mock.patch.object(cli, "watch", side_effect=AssertionError("watched")):
                with mock.patch.object(cli, "Collector") as collector:
                    code, out, err = _run(argv)
                collector.assert_not_called()          # before reading anything
                self.assertEqual(code, 2)
                self.assertEqual(out, "")
                self.assertIn(named, err)
                # Its own words, not argparse's usage, which names them all.
                self.assertNotIn("usage:", err)

    def test_what_goes_together_still_works(self):
        for argv in (["--json", "--only", "cpu"], ["--report", "-", "--short",
                                                    "--without-permissions"],
                     ["--get", "board.name", "--with-identifiers"],
                     ["--no-color", "--only", "graphics"]):
            with self.subTest(argv=argv):
                code, _out, err = _run(argv)
                self.assertEqual(code, 0, err)

    def test_watch_with_json_on_a_terminal_is_an_error(self):
        # A JSON line per turn is for another program, not for a person.
        with mock.patch.object(cli, "_on_terminal", return_value=True), \
                mock.patch.object(cli, "watch", side_effect=AssertionError("watched")):
            code, _out, err = _run(["--watch", "--json"])
        self.assertEqual(code, 2)
        self.assertIn("--json", err)

    def test_watch_with_json_to_a_program_is_one_line_a_turn(self):
        import io
        import json

        collector = mock.MagicMock()
        from tests.test_equipos import EQUIPOS, shared_snapshot
        collector.snapshot.return_value = shared_snapshot(EQUIPOS / "7800x3d")
        # Nothing read between samples: one wait a turn.
        collector.wants_between_samples.return_value = False
        out = io.StringIO()
        sleeps = iter([None, KeyboardInterrupt])

        def sleep(_seconds):
            step = next(sleeps)
            if step:
                raise step

        with mock.patch.object(cli, "time", own_time(sleep=sleep)):
            cli.watch(collector, cli.Style(False), 1.0, out=out,
                      body=lambda snapshot: cli.json_line(snapshot), plain=True)
        lines = out.getvalue().splitlines()
        self.assertEqual(len(lines), 2)
        self.assertEqual(json.loads(lines[0])["board"]["name"], "B650M AORUS ELITE AX")


class TestTheWindowsCombinations(unittest.TestCase):

    def _parsed(self, argv):
        from silux import options
        return options.window_parser().parse_args(argv)

    def test_what_doesnt_go_together(self):
        for argv, named in ((["--dark", "--light"], "--light"),
                            (["--samples", "20"], "--screenshot"),
                            (["--welcome", "2"], "--screenshot"),
                            # The window opened with nothing covered.
                            (["--anonymous"], "--screenshot"),
                            (["--anonymous", "--page", "system"], "--screenshot")):
            with self.subTest(argv=argv):
                said = options.window_clash(self._parsed(argv))
                self.assertTrue(said)
                self.assertIn(named, said)

    def test_what_goes_together(self):
        for argv in ([], ["--dark", "--compact"], ["--screenshot", "a.png", "--samples", "20"],
                     ["--screenshot", "a.png", "--welcome", "2"],
                     ["--anonymous", "--screenshot", "a.png"]):
            with self.subTest(argv=argv):
                self.assertIsNone(options.window_clash(self._parsed(argv)))

    def test_anonymous_is_said_to_hide_nothing_there(self):
        """«No tapa la ventana» read as covering the whole window."""
        from silux import i18n, options

        for language, said in (
                ("es", "--anonymous no oculta nada en la ventana: se abriría con todo a la vista."),
                ("en", "--anonymous hides nothing in the window: it would open with everything "
                       "in view.")):
            with self.subTest(language=language), i18n.speaking(language):
                self.assertTrue(options.window_clash(self._parsed(["--anonymous"])).startswith(said))

    def test_anonymous_opens_no_window_and_still_goes_to_the_terminal(self):
        import os

        from silux import launch
        from silux.ui import app

        err = io.StringIO()
        with redirect_stderr(err), self.assertRaises(SystemExit) as stopped, \
                mock.patch.object(app, "MainWindow", side_effect=AssertionError("opened")):
            app.build_app(["--anonymous"])
        self.assertEqual(stopped.exception.code, 2)
        self.assertIn("--screenshot", err.getvalue())
        display, none = {"DISPLAY": ":0"}, {"DISPLAY": "", "WAYLAND_DISPLAY": "",
                                            "QT_QPA_PLATFORM": ""}
        for argv, env in ((["--anonymous"], none), (["--anonymous", "--json"], display),
                          (["--cli", "--anonymous"], display),
                          (["--anonymous", "--report"], display)):
            with self.subTest(argv=argv), mock.patch.dict(os.environ, env), \
                    redirect_stderr(io.StringIO()), \
                    mock.patch.object(app, "main", side_effect=AssertionError("window")), \
                    mock.patch.object(cli, "main", return_value=0) as terminal:
                self.assertEqual(launch.main(argv), 0)
                terminal.assert_called_once_with(argv)


if __name__ == "__main__":
    unittest.main()
