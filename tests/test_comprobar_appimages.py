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


def folder(test, versions: dict[str, str], sums_for=None) -> pathlib.Path:
    """The two AppImages as scripts printing what `--version` prints, and
    SHA256SUMS (of `sums_for`'s contents, when it is given)."""
    tmp = tempfile.TemporaryDirectory()
    test.addCleanup(tmp.cleanup)
    where = pathlib.Path(tmp.name)
    lines = []
    for name, version in versions.items():
        suffix = "-compat" if "compat" in name else ""
        script = f"#!/bin/sh\necho 'silux {version} (20261207.1a2b3c4d{suffix})'\n"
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

    def test_a_missing_one_stops_it(self):
        where = folder(self, {tool.APPIMAGES[0]: "2026.12.7"})
        self.assertTrue(any("falta" in p for p in tool.problems("2026.12.7", where)))


if __name__ == "__main__":
    unittest.main()
