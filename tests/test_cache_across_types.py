"""An L1 or L2 shared across core types isn't: how much it is shared, unsaid.

A hand-built 6.18 kernel said a Core Ultra 5 225H's P core 0 shares its L1
with CPU 8, an E core, and Silux showed «· 2 hilos» on the L1 of a part with
no Hyper-Threading. An L1 or L2 belongs to a core or a module, of one type;
the L3, shared by P and E cores alike, keeps what the kernel says.
"""

import unittest

from tests import screens
from tests.test_equipos import EQUIPOS, shared_snapshot


def _caches(dump: str, key: str) -> dict:
    types = {t.key: t for t in shared_snapshot(EQUIPOS / dump).cpu.types}
    return {(c.level, c.kind): c for c in types[key].caches}


class TestAcrossTypes(unittest.TestCase):

    def test_the_impossible_sharing_is_unsaid(self):
        for key in ("performance", "efficiency"):
            caches = _caches("core-ultra5-225h", key)
            for kind in ("data", "instruction"):
                with self.subTest(type=key, kind=kind):
                    self.assertIsNone(caches[(1, kind)].shared_by)
                    self.assertEqual(caches[(1, kind)].instance_cpus, ())

    def test_what_can_be_shared_keeps_it(self):
        self.assertEqual(_caches("core-ultra5-225h", "efficiency")[(2, "unified")].shared_by, 4)
        self.assertEqual(_caches("core-ultra5-225h", "performance")[(3, "unified")].shared_by, 12)
        self.assertEqual(_caches("core-ultra9-285k", "performance")[(1, "data")].shared_by, 1)

    def test_on_the_page(self):
        page = screens.section("core-ultra5-225h", "CPU")
        self.assertIn("- L1 datos: 4 × 48 KiB, 12 vías línea 64 B\n", page)
        self.assertIn("- L2: 2 × 4 MiB, 16 vías línea 64 B · 4 hilos\n", page)


if __name__ == "__main__":
    unittest.main()
