"""What worked but was awkward in the terminal.

`--cpu-test render` asked for a value that could only be one; `--watch 0.1`
read the machine ten times a second, more than Silux allows itself; and
`--db-info` without a database told an AppImage user to run a tool that
isn't in it.
"""

import os
import unittest
from unittest import mock

from silux import cli, db
from tests.test_terminal_language import _run


class TestTheProcessorTest(unittest.TestCase):

    def test_without_a_value_it_is_render(self):
        with mock.patch.object(cli, "cpu_test", return_value=0) as test:
            code, _out, _err = _run(["--cpu-test"])
        self.assertEqual(code, 0)
        test.assert_called_once()
        self.assertEqual(test.call_args.args[1:], ("all", 60.0))

    def test_render_still_goes(self):
        with mock.patch.object(cli, "cpu_test", return_value=0) as test:
            code, _out, _err = _run(["--cpu-test", "render", "--threads", "one"])
        self.assertEqual(code, 0)
        self.assertEqual(test.call_args.args[1], "one")

    def test_threads_and_duration(self):
        with mock.patch.object(cli, "cpu_test", return_value=0) as test:
            code, _out, _err = _run(["--cpu-test", "--threads", "one", "--duration", "30"])
        self.assertEqual(code, 0)
        self.assertEqual(test.call_args.args[1:], ("one", 30.0))

    def test_the_old_long_names_are_gone(self):
        # One way to say each thing; and no one-letter forms, which are kept
        # for what everyone uses.
        for old in (["--cpu-test-threads", "one"], ["--cpu-test-seconds", "5"],
                    ["-t", "one"], ["-d", "5"]):
            with self.subTest(old=old), mock.patch.object(cli, "cpu_test", return_value=0):
                code, _out, err = _run(["--cpu-test", *old])
            self.assertEqual(code, 2)
            self.assertIn("unrecognized arguments", err)


class TestWatchEverySecondAtLeast(unittest.TestCase):

    def _interval(self, argv):
        with mock.patch.object(cli, "watch", return_value=0) as watch:
            code, _out, err = _run(argv)
        self.assertEqual(code, 0)
        return watch.call_args.args[2], err

    def test_less_than_a_second_is_a_second_and_said(self):
        interval, err = self._interval(["--watch", "0.1"])
        self.assertEqual(interval, 1.0)
        self.assertIn("1 s", err)

    def test_a_second_or_more_as_asked(self):
        for asked in ("1", "2.5"):
            with self.subTest(asked=asked):
                interval, err = self._interval(["--watch", asked])
                self.assertEqual(interval, float(asked))
                self.assertEqual(err, "")


class TestTheDatabaseInfo(unittest.TestCase):

    def _missing(self, environ):
        with mock.patch.object(db, "available", return_value=False), \
                mock.patch.dict(os.environ, environ):
            code, _out, err = _run(["--db-info"])
        self.assertEqual(code, 1)
        return err

    def test_in_an_appimage_it_says_to_download_it_again(self):
        err = self._missing({"APPIMAGE": "/home/x/silux-x86_64.AppImage"})
        self.assertNotIn("tools/gen_cpu_db.py", err)
        self.assertIn("again", err)

    def test_from_the_source_it_says_how_to_make_it(self):
        with mock.patch.dict(os.environ):
            os.environ.pop("APPIMAGE", None)
            err = self._missing({})
        self.assertIn("tools/gen_cpu_db.py", err)


if __name__ == "__main__":
    unittest.main()
