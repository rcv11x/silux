"""The helper, started the way the system starts it, answers.

The other tests call the helper's functions or read its commands as lists.
None of them ran the installed file by its shebang, and that is where it
broke: the kernel passes everything after the interpreter as a single
argument, so `#!/usr/bin/python3 -I -S` gave Python the option "-I -S",
which it refuses before the helper says anything.

Here the installer writes the helper into a temporary folder and the file is
executed directly, as pkexec does. As a normal user the helper answers that
it has to run as root: that answer is the proof it started. The one-use
commands (the helper and the installer travelling by argv) run the same way,
without pkexec in front.
"""

import contextlib
import io
import json
import os
import pathlib
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

from silux.privileged import client, instalar, protocol

_PIN = instalar._interpreter


def _system_python() -> str:
    """The Python the installer would pin, or this one where there is none."""
    try:
        return _PIN()
    except SystemExit:
        return sys.executable


def _first_reply(command: list[str]) -> tuple[dict, subprocess.CompletedProcess]:
    """Send a ping to whatever `command` starts and read its first line."""
    done = subprocess.run(command, input=json.dumps({"action": protocol.ACTION_PING}) + "\n",
                          capture_output=True, text=True, timeout=30)
    line = done.stdout.split("\n", 1)[0]
    try:
        return json.loads(line), done
    except ValueError:
        raise AssertionError(f"it didn't answer (exit {done.returncode}): {done.stderr!r}")


def _started(reply: dict) -> bool:
    """The helper's own answer, as root or as anybody else."""
    return (reply.get("ok") and reply.get("uid") == 0) or reply.get("error") == "not_root"


class TestTheInstalledHelperByItsShebang(unittest.TestCase):

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        root = pathlib.Path(self._tmp.name)
        self.target = root / "libexec" / "silux" / "silux-helper"
        policy = root / "actions" / "org.silux.helper.policy"
        policy.parent.mkdir(parents=True)
        for patch in (mock.patch.object(instalar, "TARGET", self.target),
                      mock.patch.object(instalar, "POLICY", policy),
                      mock.patch.object(instalar.os, "fchown", lambda *a: None),
                      mock.patch.object(instalar, "OWNER", os.getuid()),
                      mock.patch.object(instalar, "_interpreter", _system_python)):
            patch.start()
            self.addCleanup(patch.stop)
        with contextlib.redirect_stdout(io.StringIO()):
            instalar.install(instalar.from_package())

    def test_it_answers(self):
        try:
            reply, done = _first_reply([str(self.target)])
        except PermissionError:
            self.skipTest("the temporary folder is mounted noexec")
        self.assertTrue(_started(reply), (reply, done.stderr))

    def test_its_shebang_has_one_argument_with_no_spaces(self):
        """What the kernel does with it: one argument, whatever it holds."""
        first = self.target.read_text(encoding="utf-8").split("\n", 1)[0]
        interpreter, _space, argument = first[2:].partition(" ")
        self.assertTrue(os.path.isabs(interpreter), first)
        self.assertNotIn(" ", argument.strip(), first)
        self.assertNotIn("\t", argument, first)


class TestTheOneUseCommands(unittest.TestCase):
    """The helper and the installer by argv: each flag its own argument."""

    def test_every_flag_is_its_own_argument(self):
        command = client.inline_command(_system_python(), "x.py", "pass")
        for flag in command[1:command.index("-c")]:
            with self.subTest(flag=flag):
                self.assertRegex(flag, r"^-[A-Za-z]+$")

    def test_the_helper_answers(self):
        command = client.inline_command(_system_python(), "silux-helper.py",
                                        client.HELPER.read_text(encoding="utf-8"))
        reply, done = _first_reply(command)
        self.assertTrue(_started(reply), (reply, done.stderr))

    def test_the_installer_starts(self):
        """`--check` writes nothing: it says whether the helper is in place."""
        source = pathlib.Path(instalar.__file__).read_text(encoding="utf-8")
        command = client.inline_command(_system_python(), "silux-instalar.py", source,
                                        "--check")
        done = subprocess.run(command, capture_output=True, text=True, timeout=30)
        self.assertIn(done.returncode, (0, 1), done.stderr)
        self.assertIn(done.stdout.strip(), ("instalado", "no instalado"), done.stderr)


if __name__ == "__main__":
    unittest.main()
