"""`--only` asks for some sections, and `--get` for one datum, for scripts.

`--only` takes the sections by their English names, the full report's
(`home, cpu, …`), one list for the dump, `--json`, `--report` and `--watch`;
`--sections` was the same for the report only, and goes. `--get` takes a
datum by its path in the JSON, with lists by their number, and writes it
as it is: a number as a number, a text as a text, the rest as JSON.
"""

import json
import unittest

from silux import cli
from silux.model import to_jsonable
from tests.test_equipos import EQUIPOS, shared_snapshot
from tests.test_terminal_language import _run


class TestTheSectionsTable(unittest.TestCase):

    def test_every_key_of_the_json_has_its_section_or_none(self):
        # Written in one place: a key the snapshot gains has to be placed.
        keys = set(to_jsonable(shared_snapshot(EQUIPOS / "7800x3d")))
        placed = set(cli.SECTIONLESS_KEYS)
        for section_keys in cli.JSON_SECTIONS.values():
            placed |= set(section_keys)
        self.assertEqual(keys - placed, set())
        self.assertEqual(placed - keys, set())

    def test_the_sections_are_the_full_reports(self):
        try:
            from silux.ui import full_report
        except ImportError:                              # pragma: no cover
            self.skipTest("without PySide6")
        self.assertEqual(list(cli.SECTIONS), full_report.section_ids())


class TestOnly(unittest.TestCase):

    def test_json_with_only_its_sections_keys(self):
        code, out, _err = _run(["--json", "--only", "graphics,storage"])
        self.assertEqual(code, 0)
        self.assertEqual(set(json.loads(out)),
                         set(cli.JSON_SECTIONS["graphics"]) | set(cli.JSON_SECTIONS["storage"]))

    def test_the_dump_with_only_a_section(self):
        code, out, _err = _run(["--no-color", "--only", "graphics"])
        self.assertEqual(code, 0)
        self.assertIn("Radeon RX 7900 XTX", out)
        self.assertNotIn("Ryzen 7 7800X3D", out)

    def test_an_unknown_section_says_which_there_are(self):
        code, out, err = _run(["--json", "--only", "cpu,made-up"])
        self.assertEqual(code, 2)
        self.assertEqual(out, "")
        self.assertIn("made-up", err)
        self.assertIn("graphics", err)

    def test_a_section_the_dump_does_not_show(self):
        # The plain dump has every page but Home and the benchmarks: asked
        # for one of those, it says where to find it rather than nothing.
        code, out, err = _run(["--only", "benchmark"])
        self.assertEqual(code, 2)
        self.assertEqual(out, "")
        self.assertIn("--json", err)

    def test_sections_is_gone(self):
        code, _out, _err = _run(["--report", "-", "--sections", "cpu"])
        self.assertEqual(code, 2)


class TestGet(unittest.TestCase):

    def test_a_text_as_it_is(self):
        code, out, _err = _run(["--get", "board.name"])
        self.assertEqual(code, 0)
        self.assertEqual(out, "B650M AORUS ELITE AX\n")

    def test_a_list_by_its_number_and_several_in_order(self):
        code, out, _err = _run(["--get", "gpus.0.name", "--get", "cpu.types.0.cores"])
        self.assertEqual(code, 0)
        name, cores = out.splitlines()
        self.assertIn("7900 XTX", name)
        self.assertEqual(cores, "8")

    def test_a_path_that_is_not_a_value_lists_what_is_inside(self):
        # Each by the path to ask for, so the next --get is a copy away.
        code, out, _err = _run(["--get", "board"])
        self.assertEqual(code, 0)
        self.assertIn("board.name", out.splitlines())
        self.assertIn("board.vendor", out.splitlines())
        code, out, _err = _run(["--get", "gpus"])
        self.assertEqual((code, out.splitlines()[0]), (0, "gpus.0"))

    def test_a_key_that_does_not_exist(self):
        code, out, err = _run(["--get", "board.model"])
        self.assertEqual(code, 1)
        self.assertEqual(out, "")
        self.assertIn("model", err)
        self.assertIn("name", err)            # what there is at that level

    def test_a_key_without_a_value_is_an_empty_line(self):
        code, out, _err = _run(["--get", "memory_array"])
        self.assertEqual((code, out), (0, "\n"))

    def test_what_identifies_the_machine_only_with_identifiers(self):
        # The dump's own name is an example already: one that looks real.
        import dataclasses
        from unittest import mock

        snapshot = shared_snapshot(EQUIPOS / "7800x3d")
        named = dataclasses.replace(
            snapshot, system=dataclasses.replace(snapshot.system, hostname="casa-de-ana"))
        with mock.patch("tests.test_terminal_language.shared_snapshot", return_value=named):
            _code, anonymous, _err = _run(["--get", "system.hostname"])
            _code, real, _err = _run(["--get", "system.hostname", "--with-identifiers"])
        self.assertEqual(real, "casa-de-ana\n")
        self.assertNotIn("casa-de-ana", anonymous)


if __name__ == "__main__":
    unittest.main()
