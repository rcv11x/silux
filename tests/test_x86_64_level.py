"""The x86-64 level (v1 to v4): which packages a distribution can give this
processor, from the flags the kernel leaves usable. In the window, the
terminal, the JSON and the report, and nowhere on another architecture."""

import dataclasses
import json
import unittest
from unittest import mock

from silux import cli, features, render, report
from silux.i18n import _
from silux.providers import sysfs_cpu
from tests import screens
from tests.architecture import is_x86
from tests.per_dump import per_dump
from tests.test_equipos import EQUIPOS, shared_snapshot

LEVELS = {"core2-t5550": 1, "atom-n470": 1, "athlon-ii-x2-250u": 1,
          "i3-2350m": 2, "fx-8150": 2, "celeron-g3900": 2, "qemu-kvm": 2,
          "5800x3d": 3, "i9-12900k": 3, "core-ultra5-225h": 3,
          "i5-1135g7": 4, "ryzen9-7900": 4}


def flags(dump: str) -> set:
    text = (EQUIPOS / dump / "proc" / "cpuinfo").read_text(encoding="utf-8")
    line = next(line for line in text.splitlines() if line.startswith("flags"))
    return set(line.partition(":")[2].split())


class TestTheLevel(unittest.TestCase):

    def test_real_processors(self):
        for dump, level in LEVELS.items():
            with self.subTest(dump=dump):
                self.assertEqual({t.x86_64_level for t in
                                  shared_snapshot(EQUIPOS / dump).cpu.types}, {level})

    def test_a_level_needs_the_ones_below(self):
        # A bulldozer has FMA and AVX and no AVX2: v2, not «nearly v3».
        self.assertEqual(features.x86_64_level(flags("fx-8150")), 2)
        # AVX turned off when the kernel started: AVX-512 alone isn't a v4.
        self.assertEqual(features.x86_64_level(flags("ryzen9-7900") - {"avx"}), 2)

    def test_every_flag_of_the_table_counts(self):
        """Without any one of its flags, a v4 processor is at the level below."""
        whole = flags("ryzen9-7900")
        needed = {2: {"cx16", "lahf_lm", "popcnt", "pni", "sse4_1", "sse4_2", "ssse3"},
                  3: {"avx", "avx2", "bmi1", "bmi2", "f16c", "fma", "abm", "movbe", "xsave"},
                  4: {"avx512f", "avx512bw", "avx512cd", "avx512dq", "avx512vl"}}
        for level, names in needed.items():
            for name in names:
                with self.subTest(flag=name):
                    self.assertEqual(features.x86_64_level(whole - {name}), level - 1)

    def test_another_architecture_has_none(self):
        # An ARM's /proc/cpuinfo says «Features», with no `flags` line; a
        # 32-bit x86 has flags and no `lm`.
        self.assertIsNone(features.x86_64_level(frozenset()))
        self.assertIsNone(features.x86_64_level({"fpu", "sse", "sse2", "pni"}))

    def test_only_what_every_core_has(self):
        text = ("processor : 0\nflags : lm cx16 lahf_lm popcnt pni sse4_1 sse4_2 ssse3\n\n"
                "processor : 1\nflags : lm cx16\n")
        with mock.patch.object(sysfs_cpu, "read_text", return_value=text):
            self.assertEqual(sysfs_cpu.common_flags(), {"lm", "cx16"})


class TestWhereItIsSaid(unittest.TestCase):

    def test_terminal_json_and_report(self):
        snapshot = shared_snapshot(EQUIPOS / "5800x3d")
        terminal = cli.dump(snapshot, cli.Style(False), ["cpu"])
        self.assertRegex(terminal, rf"{_('cpu.field.level')}\s+x86-64-v3")
        self.assertIn("- Nivel de x86-64: x86-64-v3", report.build(snapshot))
        data = json.loads(json.dumps(dataclasses.asdict(snapshot.cpu.types[0]), default=str))
        self.assertEqual(data["x86_64_level"], 3)

    def test_no_row_without_one(self):
        snapshot = shared_snapshot(EQUIPOS / "5800x3d")
        types = tuple(dataclasses.replace(t, x86_64_level=None) for t in snapshot.cpu.types)
        arm = dataclasses.replace(snapshot, cpu=dataclasses.replace(snapshot.cpu, types=types))
        self.assertIsNone(render.x86_64_level(types[0]))
        self.assertNotIn(_("cpu.field.level"), cli.dump(arm, cli.Style(False), ["cpu"]))
        self.assertNotIn("Nivel de x86-64", report.build(arm))


class TestOnThePage(unittest.TestCase):
    pass


def _on_its_page(self, folder):
    """Each core type's card says it, on an x86-64 and on no other."""
    snapshot = shared_snapshot(folder)
    page = screens.section(folder, "CPU")
    said = [f"- Nivel de x86-64: x86-64-v{t.x86_64_level}" for t in snapshot.cpu.types
            if is_x86(snapshot)]
    self.assertEqual([line for line in page.splitlines()
                      if line.startswith("- Nivel de x86-64")], said)


per_dump(TestOnThePage, "on_its_page", _on_its_page)


if __name__ == "__main__":
    unittest.main()
