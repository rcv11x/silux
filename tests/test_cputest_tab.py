"""What the processor test's tab adds around the picture, mounted for real:
the «?» of its choices, the share of the reference machine, the star of a
preferred core, the latest result under the picture and the comparison."""

import unittest

from silux.i18n import _
from tests.test_cputest_page import Case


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


if __name__ == "__main__":
    unittest.main()
