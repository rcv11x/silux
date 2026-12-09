"""Where a machine's memory controller is the chipset's, the notice says so.

A Core 2 Duo E7400 (December 2026) read «the kernel has no such counter for
this processor's memory controller»: a Core 2 has none, its chipset does
(`db.memory_controller_in_chipset`, which Memory already uses).
"""

import unittest

from silux.i18n import _
from tests.screens import section


class TestTheNotice(unittest.TestCase):

    def test_a_core_2s_is_the_chipsets(self):
        memory = section("core2-e7400", "Memoria")
        self.assertIn(_("prov.imc.none.chipset.hint"), memory)
        self.assertNotIn(_("prov.imc.none.intel.hint"), memory)

    def test_a_core_i5s_is_the_processors(self):
        """The office's i5-10400 has its traffic: a Core i5 without it says the
        processor's."""
        memory = section("i7-4710hq", "Memoria")
        if _("prov.imc.none") in memory:
            self.assertIn(_("prov.imc.none.intel.hint"), memory)
        self.assertNotIn(_("prov.imc.none.chipset.hint"), memory)


if __name__ == "__main__":
    unittest.main()
