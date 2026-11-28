"""The name Silux suggests for a report: the day and the processor, in
lower case, with no spaces or odd symbols. Reports came named by hand as
«informe-silux-2026-11-28-tuxedo-Ryzen AI 9 HX 370 w⁄ Radeon 890M.md»,
a fraction slash standing in for the «/» a file name can't have."""

import datetime
import re
import unittest

from silux import render
from silux.i18n import _

DAY = datetime.date(2026, 11, 28)


class TestTheSuggestedName(unittest.TestCase):

    def test_each_processor(self):
        for brand, model in (
                ("AMD Ryzen AI 9 HX 370 w/ Radeon 890M", "ryzen-ai-9-hx-370"),
                ("Intel(R) Core(TM) i7-6700K CPU @ 4.00GHz", "core-i7-6700k"),
                ("AMD Ryzen 7 5800X3D 8-Core Processor", "ryzen-7-5800x3d"),
                ("12th Gen Intel(R) Core(TM) i5-12450H", "core-i5-12450h"),
                ("AMD Ryzen 5 5600G with Radeon Graphics", "ryzen-5-5600g")):
            with self.subTest(brand=brand):
                self.assertEqual(render.report_file_name(brand, DAY),
                                 f"{_('app.report.file')}-2026-11-28-{model}.md")

    def test_only_safe_characters(self):
        for brand in ("QEMU Virtual CPU version 2.5+", "Ñandú™ «X» ⁄ 9", "", None):
            with self.subTest(brand=brand):
                name = render.report_file_name(brand, DAY)
                self.assertRegex(name, r"^[a-z0-9-]+\.md$")
                self.assertNotIn("--", name)

    def test_without_a_processor_just_the_day(self):
        self.assertEqual(render.report_file_name(None, DAY),
                         f"{_('app.report.file')}-2026-11-28.md")

    def test_the_day_with_its_zeros(self):
        name = render.report_file_name("Intel Core i5-10400", datetime.date(2026, 3, 5))
        self.assertTrue(re.search(r"-2026-03-05-", name), name)


if __name__ == "__main__":
    unittest.main()
