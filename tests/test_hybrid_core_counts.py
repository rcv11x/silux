"""A hybrid's cores are physical cores, not the threads its PMUs list.

The kernel's `cpu_core` and `cpu_atom` list logical CPUs: on a 12th to 14th
gen Intel each P core has two. A core is its package, die and core_id, so a
12900K is «16 núcleos (8 P + 8 E) · 24 hilos». No dump has one, so these
are built as the kernel lays them out: the P cores' threads first, then the
E cores, each with its own core_id. A kernel older than 5.13 publishes no
PMU per type, and the split isn't made up.
"""

import pathlib
import tempfile
import unittest
from unittest import mock

from silux import render
from silux.providers import sysfs_cpu
from silux.providers.base import Draft


def _write(path: pathlib.Path, value) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(f"{value}\n", encoding="utf-8")


def build(root: pathlib.Path, p_cores: int, e_cores: int, ht: bool = True,
          pmus: bool = True) -> None:
    """P cores with two threads each (one with Hyper-Threading off, when the
    kernel lists only one per core), then E cores with one."""
    threads = []                                    # (cpu, core_id, is_p)
    # As the kernel numbers them on Alder Lake: CPU 0 and 1 are P core 0's.
    for core in range(p_cores):
        for _thread in range(2 if ht else 1):
            threads.append((len(threads), 4 * core, True))
    for e in range(e_cores):
        threads.append((len(threads), 4 * p_cores + e, False))
    count = len(threads)
    _write(root / "online", f"0-{count - 1}")
    p_cpus = [cpu for cpu, _core, is_p in threads if is_p]
    if pmus:
        _write(root / "cpu_core" / "cpus", f"0-{len(p_cpus) - 1}")
        _write(root / "cpu_atom" / "cpus", f"{len(p_cpus)}-{count - 1}")
    for cpu, core_id, _is_p in threads:
        topology = root / f"cpu{cpu}" / "topology"
        _write(topology / "physical_package_id", 0)
        _write(topology / "die_id", 0)
        _write(topology / "core_id", core_id)


class TestCores(unittest.TestCase):
    def _cpu(self, **layout):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            build(root, **layout)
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

    def _summary(self, cpu) -> str:
        return f"{render.cores_by_type(cpu)} · {render.threads(cpu.total_threads)}"

    def test_a_12900k(self):
        self.assertEqual(self._summary(self._cpu(p_cores=8, e_cores=8)),
                         "16 núcleos (8 P + 8 E) · 24 hilos")

    def test_a_14600k(self):
        self.assertEqual(self._summary(self._cpu(p_cores=6, e_cores=8)),
                         "14 núcleos (6 P + 8 E) · 20 hilos")

    def test_a_12900k_with_hyper_threading_off(self):
        self.assertEqual(self._summary(self._cpu(p_cores=8, e_cores=8, ht=False)),
                         "16 núcleos (8 P + 8 E) · 16 hilos")

    def test_a_kernel_without_a_pmu_per_type_makes_up_no_split(self):
        cpu = self._cpu(p_cores=8, e_cores=8, pmus=False)
        self.assertFalse(cpu.hybrid)
        self.assertEqual(self._summary(cpu), "16 núcleos · 24 hilos")

    def test_the_same_core_id_on_another_die_is_another_core(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            _write(root / "online", "0-7")
            for cpu in range(8):
                topology = root / f"cpu{cpu}" / "topology"
                _write(topology / "physical_package_id", 0)
                _write(topology / "die_id", cpu // 4)
                _write(topology / "core_id", cpu % 4)
            with mock.patch.object(sysfs_cpu, "SYS_CPU", str(root)), \
                    mock.patch.object(sysfs_cpu, "HYBRID_PMUS", ()):
                draft = Draft()
                sysfs_cpu.SysfsTopology().collect(draft)
                cpu = draft.freeze().cpu
        self.assertEqual(self._summary(cpu), "8 núcleos · 8 hilos")


class TestTheLowPowerCoresOfARealArrowLakeU(unittest.TestCase):
    """A Core Ultra 5 225U, as dumped: no `cpu_lowpower` PMU, and two E cores
    without L3. They came out as «2 P + 10 E»; Intel's sheet says 2 P, 8 E
    and 2 LP E-cores."""

    def test_two_p_eight_e_two_lp_e(self):
        from tests.test_equipos import EQUIPOS, shared_snapshot

        cpu = shared_snapshot(EQUIPOS / "core-ultra5-225u").cpu
        self.assertEqual(f"{render.cores_by_type(cpu)} · {render.threads(cpu.total_threads)}",
                         "12 núcleos (2 P + 8 E + 2 LP-E) · 14 hilos")
        self.assertEqual({c.index for c in cpu.logical if c.type_key == "low_power"}, {12, 13})


if __name__ == "__main__":
    unittest.main()
