"""The updater, tried by the CI with every AppImage before a release.

A copy that can't update itself leaves whoever has it without the next
version, and only another version could fix it. So each one is updated from a
GitHub made up on the runner (`tools/probar_actualizador.py`), and a release
waits for it.
"""

import importlib.util
import pathlib
import re
import unittest
from unittest import mock

from silux import updates
from tests.test_arm_in_a_release import ROOT, job

URL = "https://github.com/rcv11x/silux/releases/download/2099.1.1/"
OBJECTS = "https://objects.githubusercontent.com/github-production-release-asset/silux/"


def _tool():
    spec = importlib.util.spec_from_file_location(
        "probar_actualizador", ROOT / "tools" / "probar_actualizador.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


TOOL = _tool()


def asked(*names: str) -> list[str]:
    """What a copy asks for when it downloads these: as github.com answers,
    each from two addresses."""
    found = [f"{updates.RELEASES_URL}/latest", f"{URL}{updates.SUMS}"]
    for name in names:
        found += [URL + name, OBJECTS + name]
    return found


class TestItTakesTheOneOfItsKind(unittest.TestCase):
    """The normal one doesn't open where the compat one is needed."""

    def _took_its_own(self, machine: str, said: str, *names: str) -> bool:
        with mock.patch.object(updates, "own_architecture", lambda: machine):
            return TOOL.its_own_file(said, asked(*names))

    def test_each_its_own(self):
        for machine, mark, name in (("x86_64", "", updates.NORMAL),
                                    ("x86_64", "-compat", updates.COMPAT),
                                    ("aarch64", "", updates.ARM)):
            with self.subTest(name):
                said = f"silux 2026.12.28 (20261228.1a2b3c4d{mark})"
                self.assertTrue(self._took_its_own(machine, said, name))
                for other in {updates.NORMAL, updates.COMPAT, updates.ARM} - {name}:
                    self.assertFalse(self._took_its_own(machine, said, other))
                    self.assertFalse(self._took_its_own(machine, said, name, other))

    def test_none_is_not_its_own(self):
        self.assertFalse(self._took_its_own("x86_64", "silux 2026.12.28 (20261228.1a2b3c4d)"))


class TestTheCiDoesIt(unittest.TestCase):
    def test_with_both_of_x86_and_the_one_for_arm(self):
        x86 = job("updates")
        self.assertIn("\n    needs: build\n", x86)
        self.assertEqual(re.search(r"ai: \[(.*)\]", x86).group(1).split(", "),
                         [updates.NORMAL, updates.COMPAT])
        for name in ("updates", "arm-runs"):
            with self.subTest(job=name):
                self.assertIn('sh .github/update-itself.sh "ai/$AI"', job(name))

    def test_with_the_trial_tool_and_every_case(self):
        script = (ROOT / ".github" / "update-itself.sh").read_text(encoding="utf-8")
        self.assertIn("python3 tools/probar_actualizador.py", script)
        self.assertNotIn("--casos", script)

    def test_a_release_waits_for_it(self):
        self.assertRegex(job("appimages"), r"needs: \[.*\bupdates\b.*\]")
        self.assertIn("needs.updates.result == 'success'", job("appimages"))


if __name__ == "__main__":
    unittest.main()
