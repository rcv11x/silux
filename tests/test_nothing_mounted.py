"""With no partition mounted, the free space isn't known: it isn't zero.

Three machines on a live system from a USB disk (December 2026), with no
partition of theirs mounted, said «0 B libres» on Home and «0 B ocupados en
0 particiones montadas» on Storage. Free space is what the mounted
partitions say; with none, there is no figure to give.
"""

import unittest

from silux.i18n import _
from tests.screens import section

LIVE = "ryzen5-4600h"
MOUNTED = "5800x3d"


class TestNothingMounted(unittest.TestCase):

    def test_home_says_nothing_is_mounted(self):
        home = section(LIVE, "Inicio")
        self.assertNotIn(_("home.storage.free").format(tam="0 B"), home)
        self.assertIn(_("home.storage.nomounted"), home)

    def test_storage_says_nothing_is_mounted(self):
        storage = section(LIVE, "Almacenamiento")
        self.assertNotIn(_("storage.subtitle").format(tam="0 B", n=0), storage)
        self.assertIn(_("storage.subtitle.none"), storage)

    def test_with_partitions_mounted_the_free_space_stays(self):
        self.assertNotIn(_("home.storage.nomounted"), section(MOUNTED, "Inicio"))
        self.assertNotIn(_("storage.subtitle.none"), section(MOUNTED, "Almacenamiento"))


if __name__ == "__main__":
    unittest.main()
