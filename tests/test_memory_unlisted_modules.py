"""A firmware that lists every memory slot empty on a machine with memory.

The HP Omni 100's BIOS (AMI, 2010) answers SMBIOS with its memory array (up
to 8 GiB, no ECC) and its slots, each with size 0, which the specification
reads as «no module installed», while the system has 7.5 GiB. With
permissions, Memory said «0 modules»: a false figure. Here its dump's
snapshot (read without permissions) gets what its report showed with them.
"""

import dataclasses
import unittest

from silux.i18n import _
from silux.model import MemoryArray, MemoryModule
from tests import qt
from tests.test_equipos import EQUIPOS, shared_snapshot

GIB = 1024 ** 3


def with_its_firmwares_table():
    snapshot = shared_snapshot(EQUIPOS / "athlon-ii-x2-250u")
    return dataclasses.replace(
        snapshot,
        modules=(MemoryModule(locator="DIMM0", populated=False),
                 MemoryModule(locator="DIMM1", populated=False)),
        memory_array=MemoryArray(slots=2, max_capacity_bytes=8 * GIB, error_correction=3))


class TestEveryslotEmptyWithMemory(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        qt.app()

    def test_the_model_knows_the_table_lists_no_module(self):
        self.assertTrue(with_its_firmwares_table().modules_unlisted)
        self.assertFalse(shared_snapshot(EQUIPOS / "athlon-ii-x2-250u").modules_unlisted)

    def test_memory_says_so_instead_of_zero_modules(self):
        from tests import pantalla

        with pantalla.Ventana(with_its_firmwares_table()) as window:
            window.select_section("Memoria")
            text = "\n".join(pantalla.textos_de(window.memory_page))
        self.assertNotIn(_("mem.modules.many").format(n=0), text)
        self.assertIn(_("memory.detail.unlisted"), text)
        self.assertIn(_("memory.array.upto").format(tam="8 GiB"), text)


if __name__ == "__main__":
    unittest.main()
