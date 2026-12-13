"""AMD's boost is its fastest cores', not every type's.

A Ryzen AI 5 430 (December 2026) has one Zen 5 core and three Zen 5c. Its
CPU page gave «Maximum (silicon): 4.50 GHz · per AMD» on both types, while
the kernel's ceiling for the Zen 5c is 3.42 GHz. AMD's sheet gives one boost,
the processor's: it goes on the type with the highest ceiling, and the others
show their own.
"""

import re
import unittest

from silux.i18n import _
from tests.screens import section

DUMP = "ryzen-ai5-430"


def _type(title: str) -> str:
    cpu = section(DUMP, "CPU")
    part = re.split(r"(?m)^### ", cpu)
    return next(p for p in part if p.startswith(title))


class TestTheSheetGoesWithTheFastest(unittest.TestCase):

    def test_the_fastest_type_has_amd_s(self):
        row = _("cpu.clock.maxsilicon.sheet").format(clock="4.50 GHz")
        self.assertIn(f"- {_('cpu.clock.maxsilicon')}: {row}", _type("Núcleos Zen 5\n"))

    def test_the_others_show_their_own(self):
        zen5c = _type("Núcleos Zen 5c")
        self.assertIn(f"- {_('cpu.clock.maxsilicon')}: 3.42 GHz", zen5c)
        self.assertNotIn(_("cpu.clock.maxsilicon.sheet").format(clock="4.50 GHz"), zen5c)


if __name__ == "__main__":
    unittest.main()
