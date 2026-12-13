"""What `tools/medir_consumo.py` makes of several rounds of a measure: one
round of ten seconds says nothing about its own noise."""

import pathlib
import unittest

import tools.medir_consumo as medir
import tools.medir_historial as historial

ROOT = pathlib.Path(__file__).resolve().parent.parent


def _round(vuelta, cpu, estado="vista", pagina="Inicio", fluido=False):
    return {"estado": estado, "pagina": pagina, "fluido": fluido, "cpu": cpu,
            "rss_mb": 150.0, "vuelta": vuelta}


class TestRounds(unittest.TestCase):

    def test_the_mean_its_extremes_and_its_spread(self):
        found = medir.resumen([_round(1, 4.0), _round(2, 5.0), _round(3, 6.0),
                               _round(1, 7.0, fluido=True)])
        self.assertEqual(found[("vista", "Inicio", False)],
                         {"media": 5.0, "min": 4.0, "max": 6.0, "sigma": 1.0, "vueltas": 3})
        # One round has no spread to give.
        self.assertIsNone(found[("vista", "Inicio", True)]["sigma"])

    def test_the_table_says_them(self):
        found = medir.resumen([_round(1, 4.0), _round(2, 5.0), _round(3, 6.0)])
        self.assertEqual(medir._cifra(found[("vista", "Inicio", False)]),
                         "5.0 % (4.0–6.0, σ 1.0)")
        self.assertEqual(medir._cifra(None), "—")


class TestTheMemoryBudget(unittest.TestCase):
    """The memory the measuring tools check is the budget the rules state:
    200 MB, a warning past 180 (the author, 13 December 2026)."""

    @staticmethod
    def _text(name: str) -> str:
        return " ".join((ROOT / name).read_text(encoding="utf-8").split())

    def test_agents_md_states_what_the_tools_check(self):
        self.assertIn(f"{medir.MEMORIA_MB} MB of memory, a warning past {medir.AVISO_MB}",
                      self._text("AGENTS.md"))
        self.assertIn(f"Budget: {medir.MEMORIA_MB} MB of memory, with a warning past "
                      f"{medir.AVISO_MB}", self._text("docs/engineering.md"))

    def test_both_tools_check_the_same(self):
        self.assertEqual((historial.MEMORY_MB, historial.WARNING_MB),
                         (medir.MEMORIA_MB, medir.AVISO_MB))


if __name__ == "__main__":
    unittest.main()
