"""The memory's speed warning compares figures from one source.

A report's two Corsair CMK32GX4M2E3200C16, one kit, ran at 2133 MT/s:
module 1's SPD was read (JEDEC 2133, XMP 3200) and module 2's wasn't, so
its rating was the firmware table's, JEDEC's 2133. Memory said «it can't go
past 2133, the slowest module's», when the kit takes 3200 with XMP turned on.
A rating from the SPD and one from the firmware aren't the same figure.
"""

import unittest

from silux import render, spd
from silux.i18n import _
from silux.model import MemoryModule


def _kit_module(read: bool) -> MemoryModule:
    """One of the report's modules: its SPD read or not."""
    info = None
    if read:
        jedec = spd.Timings(name="JEDEC", speed_mts=2133, cl=15, trcd=15, trp=15,
                            tras=36, trc=50, voltage_v=1.2)
        xmp = spd.Timings(name="XMP 1", speed_mts=3200, cl=16, trcd=20, trp=20,
                          tras=38, trc=58, voltage_v=1.35)
        info = spd.SpdInfo(address="0-0050", slot=0, dram_type="DDR4", jedec=jedec,
                           profiles=(xmp,), xmp_revision="2.0", xmp_speeds_mts=(3200,),
                           decoded=True)
    return MemoryModule(populated=True, type="DDR4", size_bytes=16 << 30,
                        speed_mts=2133, configured_mts=2133, spd=info)


class TestOneKitHalfRead(unittest.TestCase):

    def setUp(self):
        self.modules = [_kit_module(read=True), _kit_module(read=False)]

    def test_it_says_to_turn_on_xmp(self):
        self.assertEqual(render.memory_speed_warning(self.modules),
                         _("mem.slow.xmp").format(rated=3200, actual=2133))

    def test_the_tooltip_says_where_each_figure_comes_from(self):
        self.assertEqual(render.memory_speed_tip(self.modules),
                         _("mem.slow.tip.profile").format(rated=3200, actual=2133,
                                                          profile="XMP"))

    def test_no_slowest_module(self):
        self.assertNotIn("2133, que es lo que da el módulo más lento",
                         render.memory_speed_warning(self.modules) or "")


class TestWithoutAProfile(unittest.TestCase):

    def test_firmware_figures_alone_promise_no_profile(self):
        """Without an SPD the 3200 may be anything: no profile is named."""
        modules = [MemoryModule(populated=True, speed_mts=3200, configured_mts=2133)]
        self.assertEqual(render.memory_speed_warning(modules),
                         _("mem.slow").format(rated=3200, actual=2133))
        self.assertEqual(render.memory_speed_tip(modules),
                         _("mem.slow.tip.bios").format(rated=3200, actual=2133))


if __name__ == "__main__":
    unittest.main()
