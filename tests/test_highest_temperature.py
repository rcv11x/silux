"""The highest of several temperatures is called that, never «the hottest».

Storage's tile said «Más caliente» over 35 °C, and someone read «very hot».
It is «Temperatura» now, one drive or many, and which one it is goes under
the figure.
"""

import dataclasses
import json
import pathlib
import re
import unittest

from silux import db
from silux.i18n import _
from silux.settings import Preferences
from silux.ui import theme
from silux.ui.pages.storage import StoragePage
from tests import qt
from tests.test_equipos import EQUIPOS, shared_snapshot

LANGUAGES = pathlib.Path(db.__file__).parent / "lang"
# «Punto caliente» and «hotspot» name a sensor, the GPU's own.
SENSOR = re.compile(r"punto (más )?caliente|hot(test|\s?)\s?(spot|point)", re.I)
COMPARED = re.compile(r"\b(más|menos) calientes?\b|\bhott(er|est)\b|\bwarmest\b", re.I)


class TestNoTextSaysHottest(unittest.TestCase):
    def test_in_either_language(self):
        for language in ("es", "en"):
            for key, text in json.loads((LANGUAGES / f"{language}.json").read_text()).items():
                with self.subTest(language=language, key=key):
                    self.assertNotRegex(SENSOR.sub("", text), COMPARED)


class TestTheTile(unittest.TestCase):
    def tile(self, snapshot):
        page = StoragePage(theme.palette_for(qt.app(), "dark"), Preferences().normalized())
        page.apply(snapshot)
        return page.tile_temp

    def test_one_drive_and_several(self):
        # One drive; five; and four of which one gives its temperature.
        five = shared_snapshot(EQUIPOS / "5800x3d")
        lone = dataclasses.replace(five, disks=tuple(
            d if d.name == "nvme0n1" else dataclasses.replace(d, temp_c=None) for d in five.disks))
        warmest = max((d for d in five.disks if d.temp_c is not None), key=lambda d: d.temp_c)
        for case, snapshot, detail in (
                ("one", shared_snapshot(EQUIPOS / "ryzen7-5800x"), "nvme0n1"),
                ("five", five, _("storage.tile.highest").format(disk=warmest.name)),
                ("one of five", lone, "nvme0n1")):
            with self.subTest(case=case):
                tile = self.tile(snapshot)
                self.assertEqual(tile.caption.text(), _("storage.tile.temperature"))
                self.assertEqual(tile.detail.text(), detail)

    def test_without_any(self):
        tile = self.tile(shared_snapshot(EQUIPOS / "i5-5200u"))
        self.assertEqual(tile.caption.text(), _("storage.tile.temperature"))
        self.assertEqual(tile.detail.text(), _("storage.notemp"))


if __name__ == "__main__":
    unittest.main()
