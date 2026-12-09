"""An AMD with two core types (Zen 5 and Zen 5c on a Ryzen AI 9 HX 370) is
split by what each core says, as the kernel does, not by a table of models.

The kernel reads CPUID leaf 0x80000026: EAX bit 30 says the cores differ
(X86_FEATURE_AMD_HTR_CORES in arch/x86/kernel/cpu/scattered.c, Linux 7.0)
and EBX bits 31:28 give each core's type, 0 performance and 1 efficiency
(`amd_type` in arch/x86/include/asm/processor.h). The answers below are
built from those two definitions. The HX 370's dump was made before Silux
asked that leaf: with it, nothing is split.
"""

import contextlib
import dataclasses
import unittest
from unittest import mock

from silux import render
from silux.i18n import _
from silux.providers import sysfs_cpu
from tests.test_equipos import EQUIPOS, shared_snapshot

# The HX 370's split, from its dump: the CPUs that reach 5.16 GHz and share
# the 16 MiB L3.
PERFORMANCE = (0, 1, 2, 3, 12, 13, 14, 15)
CPUS = tuple(range(24))


class _Pinned:
    cpu = None


def _reader(types: dict[int, int], heterogeneous=True, vendor="AuthenticAMD",
            asked: list | None = None):
    """A CPUID reader that answers leaf 0x80000026 per pinned CPU."""

    class Reader:
        vendor_id = vendor

        def supports(self, leaf):
            return True

        def __call__(self, leaf, subleaf=0):
            if asked is not None:
                asked.append((_Pinned.cpu, leaf, subleaf))
            eax = sysfs_cpu.AMD_HETEROGENEOUS if heterogeneous else 0
            return eax, types[_Pinned.cpu] << 28, 0, 0

        def close(self):
            pass

    return Reader


@contextlib.contextmanager
def _pinned(cpu):
    before, _Pinned.cpu = _Pinned.cpu, cpu
    try:
        yield
    finally:
        _Pinned.cpu = before


def _split(reader):
    with mock.patch("silux.rawcpuid.CpuidReader", reader), \
            mock.patch("silux.rawcpuid.pinned", _pinned), \
            mock.patch("silux.rawcpuid.is_supported", return_value=True):
        return sysfs_cpu._amd_cores(CPUS)


HX370 = {cpu: 0 if cpu in PERFORMANCE else 1 for cpu in CPUS}


class TestTheCoresSayWhichTheyAre(unittest.TestCase):

    def test_split_as_each_core_answers(self):
        split = _split(_reader(HX370))
        self.assertEqual(split, {"performance": list(PERFORMANCE),
                                 "efficiency": [c for c in CPUS if c not in PERFORMANCE]})

    def test_each_cpu_is_asked_pinned_so_a_dump_records_it(self):
        asked = []
        _split(_reader(HX370, asked=asked))
        self.assertEqual([cpu for cpu, leaf, subleaf in asked], list(CPUS))
        self.assertEqual({leaf for cpu, leaf, subleaf in asked}, {0x8000_0026})

    def test_cores_that_dont_differ_are_not_split(self):
        self.assertEqual(_split(_reader(HX370, heterogeneous=False)), {})

    def test_an_unknown_type_is_not_guessed(self):
        self.assertEqual(_split(_reader({**HX370, 5: 2})), {})

    def test_one_type_only_is_no_split(self):
        self.assertEqual(_split(_reader({cpu: 0 for cpu in CPUS})), {})

    def test_not_an_amd(self):
        self.assertEqual(_split(_reader(HX370, vendor="GenuineIntel")), {})


class TestTheDumpWithoutTheLeaf(unittest.TestCase):
    """Made with the 2026.11.28, which didn't ask: nothing is deduced."""

    def test_one_type(self):
        snapshot = shared_snapshot(EQUIPOS / "ryzen-ai9-hx370")
        self.assertEqual([t.key for t in snapshot.cpu.types], ["general"])


class TestTheirNames(unittest.TestCase):
    """AMD calls them neither P nor E, but «Zen 5» and «Zen 5c»."""

    def test_on_a_zen_5(self):
        # A Ryzen AI 9 HX 370: family 1Ah, model 24h, Zen 5 for the kernel.
        general = shared_snapshot(EQUIPOS / "ryzen-ai9-hx370").cpu.types[0]
        self.assertEqual(general.zen_generation, 5)
        for key, name in (("performance", "Zen 5"), ("efficiency", "Zen 5c")):
            with self.subTest(key=key):
                cpu_type = dataclasses.replace(general, key=key)
                self.assertEqual(render.core_type_label(cpu_type, hybrid=True),
                                 _("core.type.amd.zen").format(nombre=name))

    def test_the_split_by_their_names(self):
        snapshot = shared_snapshot(EQUIPOS / "ryzen-ai9-hx370")
        general = snapshot.cpu.types[0]
        types = (dataclasses.replace(general, key="performance", cores=4),
                 dataclasses.replace(general, key="efficiency", cores=8))
        cpu = dataclasses.replace(snapshot.cpu, types=types, hybrid=True)
        self.assertEqual(render.cores_by_type(cpu), "12 núcleos (4 Zen 5 + 8 Zen 5c)")

    def test_without_a_known_generation_as_cpuid_says(self):
        general = shared_snapshot(EQUIPOS / "ryzen-ai9-hx370").cpu.types[0]
        for key, label in (("performance", "core.type.amd.performance"),
                           ("efficiency", "core.type.amd.efficiency")):
            with self.subTest(key=key):
                cpu_type = dataclasses.replace(general, key=key, disp_model=0xF0)
                self.assertIsNone(cpu_type.zen_generation)
                self.assertEqual(render.core_type_label(cpu_type, hybrid=True), _(label))

    def test_the_kernels_generations(self):
        # One of each, from the dumps: Zen 1 to Zen 5.
        for dump, generation in (("athlon-3000g", 1), ("ryzen3-4100", 2),
                                 ("5800x3d", 3), ("ryzen9-7900", 4),
                                 ("ryzen5-9600x", 5)):
            with self.subTest(dump=dump):
                cpu_type = shared_snapshot(EQUIPOS / dump).cpu.types[0]
                self.assertEqual(cpu_type.zen_generation, generation)

    def test_an_intel_keeps_p_and_e(self):
        types = shared_snapshot(EQUIPOS / "i7-12700kf").cpu.types
        self.assertEqual({render.core_type_label(t, hybrid=True) for t in types},
                         {_("core.type.p"), _("core.type.e")})


if __name__ == "__main__":
    unittest.main()
