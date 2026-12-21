"""A count of one reads in the singular.

5800x3d's System said «13 desde el arranque, de 1 tipos», and the terminal
wrote «1 motores» of every graphics card with one shader engine. Every text
whose count can be one goes through `render.counted`, with its `.one` key.
"""

import unittest

from silux import cli, render
from silux.i18n import _
from tests.test_equipos import EQUIPOS, shared_snapshot


class TestOne(unittest.TestCase):

    def test_kernel_errors_of_one_kind(self):
        system = shared_snapshot(EQUIPOS / "5800x3d").system
        self.assertEqual(len(system.kernel_errors), 1)
        text = render.kernel_errors(system.kernel_errors)
        self.assertNotIn("1 tipos", text)
        self.assertEqual(text, _("sys.kerr.kinds.one").format(
            n=render.thousands(sum(t for _m, t in system.kernel_errors))))

    def test_one_shader_engine_in_the_terminal(self):
        # athlon-3000g's Vega 3: one shader engine.
        snapshot = shared_snapshot(EQUIPOS / "athlon-3000g")
        self.assertEqual(snapshot.gpus[0].shader_engines, 1)
        text = cli.dump(snapshot, cli.Style(enabled=False))
        self.assertIn(_("cli.dump.engines.one"), text)
        self.assertNotIn(_("cli.dump.engines").format(n=1), text)

    def test_a_mirror_of_one_temperature(self):
        # No dump has one; the sentence for it, by its count.
        text = render.counted("sensors.mirror", 1, espejo="k10temp", chip="zenpower")
        self.assertEqual(text, _("sensors.mirror.one").format(espejo="k10temp", chip="zenpower"))

    def test_a_session_of_one_sample(self):
        self.assertEqual(render.counted("report.sensors.session", 1),
                         _("report.sensors.session.one"))
        self.assertEqual(render.counted("report.sensors.session", 7),
                         _("report.sensors.session").format(n=7))


if __name__ == "__main__":
    unittest.main()
