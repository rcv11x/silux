"""A card with no driver bound: nothing is concluded about it.

A Lenovo LOQ whose nvidia module wasn't built for its new kernel (December
2026) left its RTX 4050 on the bus with no driver. Graphics said the card
«has no video outputs» (it has HDMI, and its audio function was bound),
that it «doesn't publish» its engines' usage (on the 550 driver it does),
and that the installed Vulkan driver «doesn't accept» it (no Vulkan driver
can take a card without its kernel module). «A driver is missing» already
says why nothing is read.
"""

import unittest

from silux import render
from silux.i18n import _
from tests.screens import section
from tests.test_equipos import EQUIPOS, shared_snapshot

DUMP = "i5-12450h-no-driver"


def _card():
    return next(g for g in shared_snapshot(EQUIPOS / DUMP).gpus if not g.integrated)


class TestNothingConcluded(unittest.TestCase):

    def test_it_has_no_driver(self):
        self.assertIsNone(_card().driver)

    def test_its_outputs_are_not_said_to_be_none(self):
        graphics = section(DUMP, "Gráficos")
        self.assertTrue(graphics)
        self.assertNotIn(_("gpu.displays.none"), graphics)
        self.assertIn(_("gpu.displays.nodriver"), graphics)

    def test_its_engines_are_not_said_to_be_unpublished(self):
        self.assertEqual(render.engine_gaps(_card()), [])

    def test_no_vulkan_driver_is_said_to_refuse_it(self):
        self.assertEqual(_card().api_rejections, ())

    def test_the_integrated_one_keeps_what_it_has(self):
        uhd = next(g for g in shared_snapshot(EQUIPOS / DUMP).gpus if g.integrated)
        self.assertEqual(uhd.driver, "i915")
        self.assertTrue(uhd.displays)


if __name__ == "__main__":
    unittest.main()
