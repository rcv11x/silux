"""What Silux reads since the 2026.11.28 goes into the next dump, and comes
back out of it: a dump made before only lacks it.

Each case records what a provider asks, as `volcado._collect` does, and
replays it from a `grabado.json`, as a mounted dump does:

- each CPU's answer to CPUID leaf 0x80000026 (an AMD's core type);
- NVML's declared boost and default application clocks;
- the RPM package count and the desktop's version from it.

The CPUID answers follow AMD's layout as the kernel reads it (EAX bit 30,
EBX bits 31:28, Linux 7.0); the vendor string is AMD's own.
"""

import dataclasses
import json
import struct
import unittest
from unittest import mock

from silux import nvml, rawcpuid, sysroot
from silux.providers import nvidia, system, sysfs_cpu
from silux.providers.base import Draft
from tests.arbol import arbol
from tests.test_fase0_volcados import RTX

PERFORMANCE = (0, 1, 2, 3)
CPUS = tuple(range(8))


def _amd_answers(leaf, subleaf):
    """What an AMD with two core types answers, on the CPU it's pinned to."""
    if leaf == 0:
        ebx, edx, ecx = struct.unpack("<III", b"AuthenticAMD")
        return 0x10, ebx, ecx, edx
    if leaf == 0x8000_0000:
        return 0x8000_0028, 0, 0, 0
    if leaf == sysfs_cpu.AMD_TOPOLOGY_LEAF:
        kind = 0 if rawcpuid._pinned_cpu in PERFORMANCE else 1
        return sysfs_cpu.AMD_HETEROGENEOUS, kind << 28, 0, 0
    return 0, 0, 0, 0


class _AnAmdReader(rawcpuid.CpuidReader):
    """The real reader, recording as it does, with an AMD's answers."""

    def _ask(self, leaf, subleaf):
        return _amd_answers(leaf, subleaf)


def _pinned(cpu):
    """Pinned as a mounted dump pins: no affinity, only the key."""
    import contextlib

    @contextlib.contextmanager
    def pin():
        before, rawcpuid._pinned_cpu = rawcpuid._pinned_cpu, cpu
        try:
            yield
        finally:
            rawcpuid._pinned_cpu = before
    return pin()


class TestTheCoreTypeLeaf(unittest.TestCase):

    def test_recorded_for_every_cpu_and_replayed(self):
        if not rawcpuid.is_supported():
            self.skipTest("CPUID is x86-64 only")
        sysroot.start_recording()
        try:
            with mock.patch("silux.rawcpuid.CpuidReader", _AnAmdReader), \
                    mock.patch("silux.rawcpuid.pinned", _pinned):
                split = sysfs_cpu._amd_cores(CPUS)
        finally:
            recorded = sysroot.recorded_data()
        self.assertEqual(split["performance"], list(PERFORMANCE))
        keys = recorded["cpuid"]
        for cpu in CPUS:
            self.assertIn(f"{cpu}:{sysfs_cpu.AMD_TOPOLOGY_LEAF}:0", keys)

        with arbol({"/grabado.json": json.dumps(recorded)}):
            self.assertEqual(sysfs_cpu._amd_cores(CPUS), split)


class TestNvmlsDeclaredClocks(unittest.TestCase):

    def test_recorded_and_replayed(self):
        card = dataclasses.replace(RTX, core_boost_hz=1_777_000_000,
                                   core_default_app_hz=1_320_000_000)
        live = nvidia.NvidiaGpus()
        live.client = mock.Mock(open=lambda: True, devices=lambda: [card])
        sysroot.start_recording()
        try:
            with mock.patch.object(nvidia, "runtime_states", return_value={}):
                self.assertTrue(live.available())
            live.collect(Draft())
        finally:
            recorded = sysroot.recorded_data()
        saved = recorded["nvml"]["tarjetas"][0]
        self.assertEqual((saved["core_boost_hz"], saved["core_default_app_hz"]),
                         (1_777_000_000, 1_320_000_000))

        with arbol({"/grabado.json": json.dumps(recorded)}):
            def unasked(*_args):
                raise AssertionError("this machine's NVML was asked")
            replayed = nvidia.NvidiaGpus()
            replayed.client = mock.Mock(open=unasked, devices=unasked)
            self.assertTrue(replayed.available())
            draft = Draft()
            draft.gpu(0)["pci_slot"] = card.pci_slot
            replayed.collect(draft)
        clocks = draft.gpus[0]["clocks"]
        self.assertEqual((clocks.core_boost_hz, clocks.core_default_app_hz),
                         (1_777_000_000, 1_320_000_000))

    def test_the_dataclass_carries_them(self):
        names = {f.name for f in dataclasses.fields(nvml.NvidiaGpu)}
        self.assertLessEqual({"core_boost_hz", "core_default_app_hz"}, names)


class TestRpmAndTheDesktopVersion(unittest.TestCase):
    """rpm answering as `rpm -qa --queryformat '%{NAME}\\t%{VERSION}\\n'`
    does; everything else is this module's own reading."""

    def test_recorded_and_replayed(self):
        import pathlib
        import tempfile

        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            (root / "rpm").mkdir()
            (root / "rpm" / "rpmdb.sqlite").write_text("")
            done = mock.Mock(returncode=0, stdout="plasma6-workspace\t6.5.3\nzypper\t1.14.89\n")
            sysroot.start_recording()
            try:
                with mock.patch.multiple(system, RPM_DATABASES=(str(root / "rpm"),),
                                         PACMAN_LOCAL=str(root / "none"),
                                         DPKG_STATUS=str(root / "none"), FLATPAK_APPS=(),
                                         SNAPS=str(root / "none")), \
                        mock.patch.object(system.subprocess, "run", return_value=done), \
                        mock.patch.object(system.system_deps, "program_path",
                                          return_value="/usr/bin/rpm"), \
                        mock.patch.object(system, "desktop", return_value="KDE"):
                    system.SystemIdentity().collect(Draft())
            finally:
                recorded = sysroot.recorded_data()
        self.assertEqual(recorded["plataforma"]["software"],
                         {"packages": [["rpm", 2]], "desktop_version": "6.5.3"})

        with arbol({"/grabado.json": json.dumps(recorded)}), \
                mock.patch.object(system.subprocess, "run",
                                  side_effect=AssertionError("rpm asked on this machine")):
            draft = Draft()
            system.SystemIdentity().collect(draft)
        self.assertEqual(draft.system.packages, (("rpm", 2),))
        self.assertEqual(draft.system.desktop_version, "6.5.3")

if __name__ == "__main__":
    unittest.main()
