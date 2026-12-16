"""A notice's heading by what it needs is written once (`render.NEED_TITLES`),
where four pages had a copy each; Graphics says two of them its own way."""

import unittest

from silux import render
from silux.model import Need
from silux.ui.pages import graphics


class TestNeedTitles(unittest.TestCase):

    def test_every_need_has_its_heading(self):
        self.assertEqual(set(render.NEED_TITLES), set(Need))

    def test_graphics_differs_only_in_permissions_and_the_driver(self):
        different = {need for need in Need
                     if graphics.NEED_TITLES[need] != render.NEED_TITLES[need]}
        self.assertEqual(different, {Need.ROOT, Need.DRIVER})


if __name__ == "__main__":
    unittest.main()
