"""A GPU at 0 MHz and its worked-out figures, said whole in every place.

What the evening's review found after point a):
- the terminal read «0 MHz · en reposo  de 2.52 GHz»: «en reposo de 2.52
  GHz» isn't said; now «0 MHz  de 2.52 GHz · en reposo»;
- the English figures' line wrote «fP32 compute»: a row's name opening with
  an acronym keeps it inside a sentence.

On an RX 5500 XT, at 0 MHz in its dump.
"""

import dataclasses
import unittest

from silux import cli, i18n, render
from silux.i18n import _
from tests.test_equipos import EQUIPOS, shared_snapshot


class TestTheTerminal(unittest.TestCase):

    def test_at_rest_after_the_figures(self):
        # An RX 5500 XT: a card whose last step is its maximum.
        snapshot = shared_snapshot(EQUIPOS / "ryzen5-5600g-rx5500xt")
        gpu = next(g for g in snapshot.gpus if not g.integrated)
        self.assertEqual(gpu.clocks.core_hz, 0)
        snapshot = dataclasses.replace(snapshot, gpus=(gpu,))
        text = cli.dump(snapshot, cli.Style(enabled=False), only=["graphics"])
        line = next(l for l in text.splitlines() if l.strip().startswith(_("gpu.clock.core")))
        self.assertTrue(line.rstrip().endswith(f"{render.hz(gpu.clocks.core_max_hz)} · "
                                               f"{_('gpu.clock.idle')}"), line)
        self.assertNotIn(f"{_('gpu.clock.idle')} ", line.split(" · ")[0])


class TestTheFiguresInEnglish(unittest.TestCase):

    def test_an_acronym_keeps_its_case(self):
        previous = i18n.current()
        i18n.set_language("en")
        self.addCleanup(i18n.set_language, previous)
        from silux import gpu_figures

        gpu = shared_snapshot(EQUIPOS / "i5-10400").gpus[0]
        line = render.gpu_figures_line(gpu_figures.of(gpu))
        self.assertIn("FP32", line)
        self.assertNotIn("fP32", line)


if __name__ == "__main__":
    unittest.main()
