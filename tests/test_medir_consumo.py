"""What `tools/medir_consumo.py` makes of several rounds of a measure: one
round of ten seconds says nothing about its own noise."""

import unittest

import tools.medir_consumo as medir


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


if __name__ == "__main__":
    unittest.main()
