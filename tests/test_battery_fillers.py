"""What a laptop's controller writes when it has no name for its battery
isn't one: «standard» as the model and «OEM» as the maker came out as the
Battery page's title and subtitle."""

import unittest

from tests import pantalla, qt
from tests.test_equipos import EQUIPOS, shared_snapshot


class TestFillersAreNoName(unittest.TestCase):

    def test_the_model_reads_none(self):
        battery = shared_snapshot(EQUIPOS / "ryzen-ai9-hx370").batteries[0]
        self.assertIsNone(battery.model)
        self.assertIsNone(battery.manufacturer)
        self.assertEqual(battery.technology, "Li-ion")

    def test_nor_on_its_page(self):
        from silux.i18n import _

        qt.app()
        with pantalla.Ventana(shared_snapshot(EQUIPOS / "ryzen-ai9-hx370")) as window:
            window.select_section("Batería")
            page = window.stack.currentWidget()
            texts = pantalla.textos_de(page)
            view = next(w for w in page.findChildren(object) if hasattr(w, "celda"))
            self.assertEqual(view.title.text(), _("bat.unnamed"))
            # The cell has a model the firmware doesn't say: «—», why on
            # hover (interfaz 1.8c, case 2), not a hidden row and a footnote.
            model = view.celda._values[_("bat.model")]
            self.assertTrue(model.isVisibleTo(view))
            self.assertEqual(model.full_text(), "—")
            self.assertIn(_("bat.cell.unnamed").format(campos=_("bat.piece.model")),
                          model.explanation())
        joined = "\n".join(texts)
        self.assertNotIn("standard", joined)
        self.assertNotIn("BAT0", joined)
        self.assertNotRegex(joined, r"\bOEM\b")


if __name__ == "__main__":
    unittest.main()
