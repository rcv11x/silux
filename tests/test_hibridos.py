"""What Silux shows for each hybrid family, row by row of docs/hibridos.md.

A row with a dump is checked on it. One without is built as the kernel lays
it out (its PMUs and its caches) and marked in the table to be asked for.
"""

import pathlib
import tempfile
import unittest
from unittest import mock

from silux import render
from silux.providers import sysfs_cpu
from silux.providers.base import Draft
from tests.test_equipos import EQUIPOS, shared_snapshot, volcados


def _summary(cpu) -> str:
    return render.cores_by_type(cpu)


class TestRowsWithADump(unittest.TestCase):

    def test_each_one(self):
        rows = {
            # Alder Lake
            "i9-12900k": "16 núcleos (8 P + 8 E)",
            "i7-12700": "12 núcleos (8 P + 4 E)",
            "i7-12700kf": "12 núcleos (8 P + 4 E)",
            "i5-12450h": "8 núcleos (4 P + 4 E)",
            # Arrow Lake-S
            "core-ultra5-245k": "14 núcleos (6 P + 8 E)",
            # Arrow Lake-U
            "core-ultra5-225u": "12 núcleos (2 P + 8 E + 2 LP-E)",
        }
        for dump, expected in rows.items():
            with self.subTest(dump=dump):
                self.assertEqual(_summary(shared_snapshot(EQUIPOS / dump).cpu), expected)

    def test_no_amd_says_p_or_e(self):
        for folder in volcados():
            cpu = shared_snapshot(folder).cpu
            if not cpu.types or cpu.types[0].vendor != "AMD":
                continue
            with self.subTest(dump=folder.name):
                text = _summary(cpu)
                self.assertNotRegex(text, r"\d (P|E|LP-E)\b")


def _write(path: pathlib.Path, value) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(f"{value}\n", encoding="utf-8")


def _build(root: pathlib.Path, p: int, e: int, lp: int, lowpower_pmu: bool) -> None:
    """P cores with two threads, E cores sharing the P cores' L3, and LP-E
    cores with no L3, as Meteor Lake, Arrow Lake-H and Lunar Lake have them.
    The kernel lists the LP-E with the E cores (`cpu_atom`) unless it has
    `cpu_lowpower` for them."""
    threads = [(n, n // 2, "p") for n in range(2 * p)]
    threads += [(2 * p + n, p + n, "e") for n in range(e)]
    threads += [(2 * p + e + n, p + e + n, "lp") for n in range(lp)]
    count = len(threads)
    with_l3 = ",".join(str(cpu) for cpu, _core, kind in threads if kind != "lp")
    _write(root / "online", f"0-{count - 1}")
    _write(root / "cpu_core" / "cpus", f"0-{2 * p - 1}")
    atom = [cpu for cpu, _core, kind in threads if kind == "e" or (kind == "lp" and not lowpower_pmu)]
    if atom:
        _write(root / "cpu_atom" / "cpus", ",".join(map(str, atom)))
    if lowpower_pmu and lp:
        _write(root / "cpu_lowpower" / "cpus",
               ",".join(str(cpu) for cpu, _core, kind in threads if kind == "lp"))
    for cpu, core_id, kind in threads:
        base = root / f"cpu{cpu}"
        _write(base / "topology" / "physical_package_id", 0)
        _write(base / "topology" / "die_id", 0)
        _write(base / "topology" / "core_id", core_id)
        if kind != "lp":
            _write(base / "cache" / "index3" / "level", 3)
            _write(base / "cache" / "index3" / "shared_cpu_list", with_l3)


class TestRowsWithoutADump(unittest.TestCase):

    def _cpu(self, **layout):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            _build(root, **layout)
            # An x86's folder, wherever the suite runs; `machine` stays the
            # runner's, or an ARM would run CPUID's machine code.
            with mock.patch.object(sysfs_cpu.features, "is_x86", lambda _machine: True), \
                    mock.patch.object(sysfs_cpu, "SYS_CPU", str(root)), \
                    mock.patch.object(sysfs_cpu, "HYBRID_PMUS", (
                        (str(root / "cpu_core"), "performance"),
                        (str(root / "cpu_atom"), "efficiency"),
                        (str(root / "cpu_lowpower"), "low_power"))):
                draft = Draft()
                sysfs_cpu.SysfsTopology().collect(draft)
                return draft.freeze().cpu

    def test_meteor_lake(self):
        # Core Ultra 7 155H: the LP-E with the E cores in `cpu_atom`.
        self.assertEqual(_summary(self._cpu(p=6, e=8, lp=2, lowpower_pmu=False)),
                         "16 núcleos (6 P + 8 E + 2 LP-E)")

    def test_arrow_lake_h_with_cpu_lowpower(self):
        # Core Ultra 7 255H on Linux 6.13 or later: the PMU and the caches agree.
        self.assertEqual(_summary(self._cpu(p=6, e=8, lp=2, lowpower_pmu=True)),
                         "16 núcleos (6 P + 8 E + 2 LP-E)")

    def test_lunar_lake(self):
        # Core Ultra 7 258V: four P cores and four LP E-cores, no other E.
        self.assertEqual(_summary(self._cpu(p=4, e=0, lp=4, lowpower_pmu=False)),
                         "8 núcleos (4 P + 4 LP-E)")


if __name__ == "__main__":
    unittest.main()
