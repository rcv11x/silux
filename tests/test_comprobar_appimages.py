"""The check before publishing: every AppImage matches its sum and says
exactly the release's tag. One built before the publishing commit says the
previous version, and the updater would offer the release forever."""

import hashlib
import importlib.util
import pathlib
import tempfile
import unittest

from tests.architecture import appimage

ROOT = pathlib.Path(__file__).resolve().parent.parent
_spec = importlib.util.spec_from_file_location("comprobar_appimages",
                                               ROOT / "tools" / "comprobar_appimages.py")
tool = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(tool)


FILES = tool.files_of()


def folder(test, versions: dict[str, str], sums_for=None, mark="") -> pathlib.Path:
    """The AppImages for x86 as scripts printing what `--version` prints; the
    one for ARM as its header, and what the CI wrote of it; and SHA256SUMS
    (of `sums_for`'s contents, when it is given). `mark`: the «+» of one
    built with changes not committed."""
    tmp = tempfile.TemporaryDirectory()
    test.addCleanup(tmp.cleanup)
    where = pathlib.Path(tmp.name)
    lines = []
    for name, version in versions.items():
        suffix = "-compat" if "compat" in name else ""
        said = f"silux {version} (20261207.1a2b3c4d{mark}{suffix})"
        contents = appimage("aarch64") if name == tool.ARM else f"#!/bin/sh\necho '{said}'\n".encode()
        (where / name).write_bytes(contents)
        digest = hashlib.sha256((sums_for or {}).get(name) or contents).hexdigest()
        lines.append(f"{digest}  {name}")
        if name == tool.ARM:
            (where / tool.ARM_SAYS).write_text(f"{lines[-1]}\n{said}\n")
    (where / tool.SUMS).write_text("\n".join(lines) + "\n")
    return where


class TestTheOneForArm(unittest.TestCase):
    """It can't be asked its version on an x86: what the CI wrote where it was
    built is read instead, tied to it by its sum."""

    HEAD = "1a2b3c4d" + "0" * 32

    def _folder(self, version="2026.12.31", **how):
        return folder(self, {name: version for name in FILES}, **how)

    def problem(self, where, **how) -> str:
        [said] = tool.problems("2026.12.31", where, self.HEAD, **how)
        return said

    def test_it_is_the_updater_s_three(self):
        from silux import updates

        self.assertEqual(set(FILES), {name for names in updates.FILES.values() for name in names})
        self.assertEqual(tool.problems("2026.12.31", self._folder(), self.HEAD), [])

    def test_its_version_and_its_commit(self):
        where = self._folder()
        said = where / tool.ARM_SAYS
        real = said.read_text()
        for wrong, why in (("2026.12.26 (20261207.1a2b3c4d)", "2026.12.26"),
                           ("2026.12.31 (20261207.9f9f9f9f)", "hecha desde 9f9f9f9f"),
                           ("2026.12.31 (20261207.1a2b3c4d+)", "sin commitear"),
                           ("2026.12.31 (20261207.1a2b3c4d-prueba)", "hecha desde None")):
            with self.subTest(wrong=wrong):
                said.write_text(real.replace("2026.12.31 (20261207.1a2b3c4d)", wrong))
                self.assertIn(why, self.problem(where))

    def test_what_was_written_is_of_that_very_file(self):
        where = self._folder()
        (where / tool.ARM_SAYS).write_text(f"{'0' * 64}  {tool.ARM}\nsilux 2026.12.31 (20261207.1a2b3c4d)\n")
        self.assertIn("es de otra AppImage", self.problem(where))
        (where / tool.ARM_SAYS).unlink()
        self.assertIn("falta silux-aarch64.txt", self.problem(where))

    def test_one_for_x86_under_its_name_is_refused(self):
        where = self._folder()
        x86 = appimage("x86_64")
        (where / tool.ARM).write_bytes(x86)
        sums = where / tool.SUMS
        sums.write_text("\n".join(line for line in sums.read_text().splitlines() if tool.ARM not in line)
                        + f"\n{hashlib.sha256(x86).hexdigest()}  {tool.ARM}\n")
        self.assertIn("no es una AppImage para ARM", self.problem(where))

    def test_missing_it_says_how_to_go_without_it(self):
        where = folder(self, {name: "2026.12.31" for name in tool.APPIMAGES})
        for said in ("falta silux-aarch64.AppImage", "without_arm=true", "--sin-arm"):
            self.assertIn(said, self.problem(where))
        self.assertEqual(tool.main(["2026.12.31", str(where)]), 1)

    def test_without_it_on_purpose(self):
        where = folder(self, {name: "2026.12.31" for name in tool.APPIMAGES})
        self.assertEqual(tool.problems("2026.12.31", where, self.HEAD, without_arm=True), [])
        self.assertEqual(tool.main(["2026.12.31", str(where), "--sin-arm"]), 0)

    def test_without_it_the_sums_dont_name_it(self):
        """The copies for ARM read the sums: named there, they would offer a
        version whose file isn't in the release."""
        self.assertIn("nombra silux-aarch64.AppImage", self.problem(self._folder(), without_arm=True))


class TestTheCheck(unittest.TestCase):
    def test_the_version_line(self):
        self.assertEqual(tool.version_of("silux 2026.12.6.1 (20261205.7e7414bb-compat)\n"),
                         "2026.12.6.1")
        self.assertIsNone(tool.version_of(""))

    def test_all_saying_the_tag_pass(self):
        where = folder(self, {name: "2026.12.7" for name in FILES})
        self.assertEqual(tool.problems("2026.12.7", where), [])
        self.assertEqual(tool.main(["2026.12.7", str(where)]), 0)

    def test_one_built_before_the_publishing_commit_stops_it(self):
        where = folder(self, {**{name: "2026.12.7" for name in FILES}, tool.APPIMAGES[1]: "2026.12.6.1"})
        [problem] = tool.problems("2026.12.7", where)
        self.assertIn("2026.12.6.1", problem)
        self.assertEqual(tool.main(["2026.12.7", str(where)]), 1)

    def test_one_not_matching_its_sum_stops_it(self):
        for name in (tool.APPIMAGES[0], tool.ARM):
            with self.subTest(name):
                where = folder(self, {name: "2026.12.7" for name in FILES},
                               sums_for={name: b"something else"})
                [problem] = tool.problems("2026.12.7", where)
                self.assertIn(f"{name}: no coincide con {tool.SUMS}", problem)

    def test_a_correction_with_its_fourth_number_passes(self):
        where = folder(self, {name: "2026.12.8.1" for name in FILES})
        self.assertEqual(tool.problems("2026.12.8.1", where), [])
        # The version it corrects, still inside, stops it.
        where = folder(self, {name: "2026.12.8" for name in FILES})
        self.assertEqual(len(tool.problems("2026.12.8.1", where)), 3)

    def test_a_tag_the_updater_cant_read_stops_it(self):
        for tag in ("v2026.12.8", "2026.12.8-1", "2026.12.8.1.1", "0.5.0rc1"):
            with self.subTest(tag=tag):
                where = folder(self, {name: tag for name in FILES})
                [problem] = tool.problems(tag, where)
                self.assertIn("no es una versión", problem)

    def test_built_with_changes_not_committed_stops_it(self):
        where = folder(self, {name: "2026.12.7" for name in FILES}, mark="+")
        found = tool.problems("2026.12.7", where, "1a2b3c4d" + "0" * 32)
        self.assertEqual(len([p for p in found if "sin commitear" in p]), 3, found)

    def test_a_missing_one_stops_it(self):
        where = folder(self, {tool.APPIMAGES[0]: "2026.12.7"})
        self.assertTrue(any("falta" in p for p in tool.problems("2026.12.7", where)))


if __name__ == "__main__":
    unittest.main()
