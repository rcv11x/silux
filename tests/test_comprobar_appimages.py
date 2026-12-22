"""The check before publishing: both AppImages match their sums and say
exactly the release's tag. One built before the publishing commit says the
previous version, and the updater would offer the release forever."""

import hashlib
import importlib.util
import pathlib
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
_spec = importlib.util.spec_from_file_location("comprobar_appimages",
                                               ROOT / "tools" / "comprobar_appimages.py")
tool = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(tool)


def folder(test, versions: dict[str, str], sums_for=None, mark="") -> pathlib.Path:
    """The two AppImages as scripts printing what `--version` prints, and
    SHA256SUMS (of `sums_for`'s contents, when it is given). `mark`: the «+»
    of one built with changes not committed."""
    tmp = tempfile.TemporaryDirectory()
    test.addCleanup(tmp.cleanup)
    where = pathlib.Path(tmp.name)
    lines = []
    for name, version in versions.items():
        suffix = "-compat" if "compat" in name else ""
        script = f"#!/bin/sh\necho 'silux {version} (20261207.1a2b3c4d{mark}{suffix})'\n"
        (where / name).write_text(script)
        digest = hashlib.sha256(((sums_for or {}).get(name) or script).encode()).hexdigest()
        lines.append(f"{digest}  {name}")
    (where / tool.SUMS).write_text("\n".join(lines) + "\n")
    return where


class TestTheCheck(unittest.TestCase):
    def test_the_version_line(self):
        self.assertEqual(tool.version_of("silux 2026.12.6.1 (20261205.7e7414bb-compat)\n"),
                         "2026.12.6.1")
        self.assertIsNone(tool.version_of(""))

    def test_both_saying_the_tag_pass(self):
        where = folder(self, {name: "2026.12.7" for name in tool.APPIMAGES})
        self.assertEqual(tool.problems("2026.12.7", where), [])
        self.assertEqual(tool.main(["2026.12.7", str(where)]), 0)

    def test_one_built_before_the_publishing_commit_stops_it(self):
        where = folder(self, {tool.APPIMAGES[0]: "2026.12.7", tool.APPIMAGES[1]: "2026.12.6.1"})
        [problem] = tool.problems("2026.12.7", where)
        self.assertIn("2026.12.6.1", problem)
        self.assertEqual(tool.main(["2026.12.7", str(where)]), 1)

    def test_one_not_matching_its_sum_stops_it(self):
        where = folder(self, {name: "2026.12.7" for name in tool.APPIMAGES},
                       sums_for={tool.APPIMAGES[0]: "something else"})
        [problem] = tool.problems("2026.12.7", where)
        self.assertIn(tool.SUMS, problem)

    def test_a_correction_with_its_fourth_number_passes(self):
        where = folder(self, {name: "2026.12.8.1" for name in tool.APPIMAGES})
        self.assertEqual(tool.problems("2026.12.8.1", where), [])
        # The version it corrects, still inside, stops it.
        where = folder(self, {name: "2026.12.8" for name in tool.APPIMAGES})
        self.assertEqual(len(tool.problems("2026.12.8.1", where)), 2)

    def test_a_tag_the_updater_cant_read_stops_it(self):
        for tag in ("v2026.12.8", "2026.12.8-1", "2026.12.8.1.1", "0.5.0rc1"):
            with self.subTest(tag=tag):
                where = folder(self, {name: tag for name in tool.APPIMAGES})
                [problem] = tool.problems(tag, where)
                self.assertIn("no es una versión", problem)

    def test_built_with_changes_not_committed_stops_it(self):
        where = folder(self, {name: "2026.12.7" for name in tool.APPIMAGES}, mark="+")
        found = tool.problems("2026.12.7", where, "1a2b3c4d" + "0" * 32)
        self.assertEqual(len([p for p in found if "sin commitear" in p]), 2, found)

    def test_a_missing_one_stops_it(self):
        where = folder(self, {tool.APPIMAGES[0]: "2026.12.7"})
        self.assertTrue(any("falta" in p for p in tool.problems("2026.12.7", where)))


if __name__ == "__main__":
    unittest.main()
