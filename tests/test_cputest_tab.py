"""What the processor test's tab adds around the picture, mounted for real:
the «?» of its choices, the share of the reference machine, the star of a
preferred core, the latest result under the picture and the comparison."""

import unittest
from unittest import mock

from silux import render
from silux.i18n import _
from tests.test_cputest_page import Case
from tests.test_equipos import EQUIPOS, shared_snapshot


class TestTheHelp(Case):
    def test_the_test_and_its_length_say_what_their_options_are(self):
        section = self.section()
        self.assertEqual(section.test_help.toolTip(), _("cputest.help.test"))
        self.assertEqual(section.length_help.toolTip(), _("cputest.help.length"))
        for mark in (section.test_help, section.length_help):
            self.assertTrue(mark.isVisibleTo(section))
        # Every length the list offers is explained.
        for key in ("cputest.length.quick", "cputest.length.standard",
                    "cputest.length.stability"):
            self.assertIn(_(key).split(" ·")[0], _("cputest.help.length"))


class TestThePreferredCores(Case):
    def test_each_thread_of_a_preferred_core_gets_its_dot(self):
        snapshot = shared_snapshot(EQUIPOS / "5800x3d")
        preferred = render.best_core_ids(snapshot.cpu.logical)
        self.assertTrue(preferred)
        section = self.section()
        section.apply(snapshot)
        mosaic = section.cores_panel.mosaic
        with mock.patch.object(type(mosaic), "_paint_preferred") as dot:
            mosaic.repaint()
        marked = {mosaic._cell(index).topLeft().toTuple()
                  for index, logical in enumerate(mosaic._cpus) if logical.core_id in preferred}
        self.assertEqual(len(marked), 2 * len(preferred))
        self.assertEqual({call.args[1].topLeft().toTuple() for call in dot.call_args_list},
                         marked)

    def test_the_dot_is_in_the_accent_chosen(self):
        from silux.settings import Preferences
        from silux.ui import theme
        from silux.ui.pages.cputest import CoreMosaic

        snapshot = shared_snapshot(EQUIPOS / "5800x3d")
        palette = theme.tinted(theme.DARK, "green")
        mosaic = CoreMosaic(palette, Preferences().normalized())
        self.addCleanup(mosaic.deleteLater)
        mosaic.resize(400, 200)
        mosaic.set_cpus(snapshot)
        image = mosaic.grab().toImage()
        index = next(i for i, logical in enumerate(mosaic._cpus)
                     if logical.core_id in mosaic._preferred)
        cell = mosaic._cell(index)
        radius = max(2.0, mosaic.side * 0.09)
        centre = image.pixelColor(round(cell.right() - radius - 3), round(cell.top() + radius + 3))
        self.assertEqual(centre.name(), palette.q("accent").name())
        # Its clock is in what its square says under the pointer.
        tip = mosaic.tip(index)
        self.assertIn(render.hz(mosaic._cpus[index].freq_hz, 2), tip)
        self.assertIn(_("cputest.cell.preferred"), tip)


if __name__ == "__main__":
    unittest.main()
