"""Whether the processor has 3D V-Cache, said in CPU and Caches from its own
L3 (`model.stacked_l3`): on the 5800X3D and the 7800X3D, and only there. A
5800X or a 9600X doesn't get a «no», nor an Intel or a Zen 2 anything."""

import unittest

from silux.i18n import _
from tests import pantalla, qt
from tests.test_equipos import EQUIPOS, shared_snapshot

CASES = (("5800x3d", "sí, 96 MiB de L3"), ("7800x3d", "sí, 96 MiB de L3"),
         ("ryzen7-5800x", None), ("ryzen5-9600x", None), ("athlon-3000g", None),
         ("i5-10400", None))


class TestOnThePages(unittest.TestCase):
    def test_cpu_and_caches(self):
        from PySide6.QtWidgets import QLabel

        qt.app()
        for dump, expected in CASES:
            with self.subTest(dump=dump), pantalla.Ventana(shared_snapshot(EQUIPOS / dump)) as w:
                w.select_section("CPU")
                [section] = w.cpu_page._sections.values()
                row = section.processor.value_label(_("cpu.field.vcache"))
                self.assertEqual(row.isVisibleTo(section), expected is not None)
                if expected is not None:
                    self.assertEqual(row.full_text(), expected)
                w.select_section("Cachés")
                chips = " ".join(label.text() for label in
                                 w.caches_page.chips.findChildren(QLabel))
                self.assertEqual("3D V-Cache" in chips, expected is not None)


if __name__ == "__main__":
    unittest.main()
