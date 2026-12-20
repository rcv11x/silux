"""With a base set by hand, the kernel's minimum is no more the processor's
than its maximum.

A newer amd-pstate works the minimum out from the firmware's base, like the
maximum: with the base raised, «Mínima: 614 MHz × 6.1» where the firmware
says 550 MHz. An older one gives the firmware's own figure, which the base
doesn't touch, and that stays.
"""

import unittest

from silux.i18n import _
from tests.test_equipos import EQUIPOS, shared_snapshot


def _cpu_page(dump: str) -> str:
    from silux.ui import full_report
    from tests import qt

    qt.app()
    return full_report.build(shared_snapshot(EQUIPOS / dump), sections=["cpu"])


class TestTheMinimum(unittest.TestCase):

    def test_worked_out_from_the_base_it_goes(self):
        clocks = shared_snapshot(EQUIPOS / "ryzen7-5800x").cpu.types[0].clocks
        self.assertIsNone(clocks.min_hz)
        # No figure worked out from a base set by hand: «—», with why
        # (interfaz 1.6).
        self.assertIn(f"- {_('cpu.clock.min')}: —", _cpu_page("ryzen7-5800x"))

    def test_the_firmwares_own_stays(self):
        clocks = shared_snapshot(EQUIPOS / "ryzen7-5800x-nouveau").cpu.types[0].clocks
        self.assertEqual(clocks.min_hz, 550_000_000)
        self.assertIn(f"- {_('cpu.clock.min')}: 550 MHz", _cpu_page("ryzen7-5800x-nouveau"))


if __name__ == "__main__":
    unittest.main()
