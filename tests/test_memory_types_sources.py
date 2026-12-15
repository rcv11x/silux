"""A firmware's «DDR3» says nothing against an SPD's «DDR3L».

A report's two Hikstorage HKED3081BAB2H3HA1, one part, both DDR3L: module
1's SPD was read and declares 1.35 V; module 2's wasn't, and SMBIOS, which
has no type for the low-voltage DDR3, calls it DDR3. Memory's header said
«DDR3 · DDR3L». Another report's pair is mixed for real, both read from their
SPD: a Kingston at 1.5 V and a Hynix at 1.35 V. That one stays.
"""

import unittest

from silux import render, spd
from silux.i18n import _
from silux.model import MemoryModule


def _module(read_voltages=None) -> MemoryModule:
    """A DDR3 module, its SPD read with these voltages, or not read."""
    info = None
    if read_voltages is not None:
        info = spd.SpdInfo(address="9-0050", slot=0, dram_type="DDR3",
                           voltages_v=read_voltages, decoded=True)
    return MemoryModule(populated=True, type="DDR3", size_bytes=8 << 30,
                        speed_mts=1600, configured_mts=1600, spd=info)


class TestTheHeader(unittest.TestCase):

    def test_one_part_half_read_is_one_type(self):
        modules = [_module((1.35, 1.5)), _module(None)]
        self.assertEqual(render.memory_types(modules), ["DDR3L"])

    def test_a_real_mix_stays(self):
        modules = [_module((1.5,)), _module((1.35, 1.5))]
        self.assertEqual(render.memory_types(modules), ["DDR3", "DDR3L"])


class TestTheModulesRow(unittest.TestCase):

    def test_the_firmwares_type_says_so(self):
        self.assertEqual(render.memory_module_type(_module(None)),
                         f"DDR3 · {_('memory.source.bios')}")

    def test_the_spds_does_not(self):
        self.assertEqual(render.memory_module_type(_module((1.35, 1.5))), "DDR3L")


if __name__ == "__main__":
    unittest.main()
