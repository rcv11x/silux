"""What the kernel flags on each engine goes «For experts», not in the table.

An Arc A770 (December 2026) showed «Sabe hacer: hevc, sfc» on its video
engines: i915's `engine/*/capabilities` only has those two flags, and in the
engines' table they read as the card's codecs, as if it did nothing but
HEVC (it decodes AV1). The table keeps the engine, its role and its use; the
flags go to «For experts», with what they mean in their tooltip.
"""

import unittest

from silux import render
from silux.i18n import _
from silux.model import GpuEngine
from tests.screens import section

ARC = "ryzen7-5800x-arc-a770"


class TestTheFlags(unittest.TestCase):

    def test_engines_with_the_same_flags_together(self):
        engines = [GpuEngine(name="rcs0"), GpuEngine(name="vcs0", capabilities=("hevc", "sfc")),
                   GpuEngine(name="vcs1", capabilities=("hevc", "sfc")),
                   GpuEngine(name="vecs0", capabilities=("sfc",))]
        self.assertEqual(render.engine_flags(engines), "vcs0, vcs1: hevc, sfc · vecs0: sfc")

    def test_none_says_nothing(self):
        self.assertEqual(render.engine_flags([GpuEngine(name="rcs0")]), "")

    def test_on_the_arc_s_page(self):
        page = section(ARC, "Gráficos")
        header = next(line for line in page.splitlines() if line.startswith("| MOTOR |"))
        self.assertNotIn("SABE HACER", header)
        self.assertIn(f"- {_('gpu.expert.engineflags')}: vcs0, vcs1: hevc, sfc · vecs0, vecs1: sfc",
                      page)

    def test_in_the_terminal_apart_too(self):
        from silux import cli
        from tests.test_equipos import EQUIPOS, shared_snapshot

        text = cli.dump(shared_snapshot(EQUIPOS / ARC), cli.Style(enabled=False))
        engines = [line for line in text.splitlines() if line.lstrip().startswith("vcs")]
        self.assertTrue(engines)
        for line in engines:
            with self.subTest(line=line.strip()):
                self.assertNotIn("hevc", line)
        flags = next(line for line in text.splitlines() if _("gpu.expert.engineflags") in line)
        self.assertIn("vcs0, vcs1: hevc, sfc · vecs0, vecs1: sfc", flags)


if __name__ == "__main__":
    unittest.main()
