"""What a disk wrote in a unit only guessed, and nothing to check it with.

An unbranded SATA SSD («SSD 512GB»), not in smartmontools' table and not
mounted, said «Escrito en total: 2,4 MB» and «Leído: 1,7 MB» after 8 561
hours: 512-byte sectors, guessed. With something mounted, what it holds
checks the guess; with nothing, neither total is shown, and the card says
why. SMART isn't in a dump (it needs permissions): the values are the
report's.
"""

import unittest

from silux import smart
from silux.model import Disk, Partition
from silux.providers import storage
from tests.test_smart import tabla_ata

# The report's: hours, written and read.
TABLE = tabla_ata([(9, 100, 8561), (241, 100, 4623), (242, 100, 3228)])


def _shown(model, vendor=None, used=None):
    health = smart.parse(TABLE, "ata", vendor=vendor, model=model)
    partitions = (Partition(name="sda1", used_bytes=used),) if used is not None else ()
    return storage._fits_what_is_used(health, Disk(name="sda", partitions=partitions))


class TestAGuessedUnit(unittest.TestCase):

    def test_unmounted_neither_total_is_shown(self):
        health = _shown("SSD 512GB")
        self.assertIsNone(health.written_bytes)
        self.assertIsNone(health.read_bytes)
        self.assertTrue(health.counters_unchecked)

    def test_a_known_unit_needs_no_check(self):
        """A Kingston A400 counts GiB (smartmontools' drive database)."""
        health = _shown("KINGSTON SA400S37240G", vendor="Kingston")
        self.assertEqual(health.written_bytes, 4623 * 1024 ** 3)
        self.assertFalse(health.counters_unchecked)

    def test_what_it_holds_checks_a_guess(self):
        health = _shown("SSD 512GB", used=1_000_000)
        self.assertEqual(health.written_bytes, 4623 * 512)
        self.assertEqual(health.read_bytes, 3228 * 512)
        self.assertFalse(health.counters_unchecked)


class TestAReadCounterNobodyNamed(unittest.TestCase):
    """A Crucial MX500: smartmontools' family gives its 246 in sectors and
    says nothing of its 247, Host_Program_Page_Count, which came out as
    «Leído en total: 125 GB». The report's values: hours, 246 and 247."""

    TABLE = tabla_ata([(9, 100, 6730), (246, 100, 14_595_758_695), (247, 100, 244_526_510)])

    def test_its_read_isn_t_shown(self):
        health = smart.parse(self.TABLE, "ata", vendor="Crucial", model="CT500MX500SSD1")
        partitions = (Partition(name="sdb1", used_bytes=100_000_000_000),)
        health = storage._fits_what_is_used(health, Disk(name="sdb", partitions=partitions))
        self.assertIsNotNone(health.written_bytes)
        self.assertIsNone(health.read_bytes)
        self.assertTrue(health.read_unchecked)


if __name__ == "__main__":
    unittest.main()
