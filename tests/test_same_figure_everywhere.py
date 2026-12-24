"""One figure is written one way: rounded once, and with the same decimals.

33.2 MiB of 6.0 GiB of swap, 0.54 %, was «0 %» on Memory and «0.5 %» in
Sensors: the model had already made it 0.5, and 0.5 rounds to 0. And a
battery said «14 W» and, beside it, «at the current 13.9 W».
"""

import dataclasses
import unittest

from silux import cli, render
from silux.i18n import _
from silux.settings import Preferences
from silux.ui import theme
from silux.ui.pages.battery import BatteryPage, _SeccionBateria
from silux.ui.pages.memory import MemoryPage
from tests import qt
from tests.pantalla import textos_de
from tests.test_equipos import EQUIPOS, shared_snapshot


def page(kind, snapshot):
    made = kind(theme.palette_for(qt.app(), "dark"), Preferences().normalized())
    made.apply(snapshot)
    return made


class TestRoundedOnce(unittest.TestCase):
    def test_a_share_whole(self):
        for part, whole, said in ((33_960, 6_291_452, "1"), (0, 100, "0"), (455, 1000, "46"),
                                  (4549, 10_000, "45"), (100, 100, "100")):
            with self.subTest(part=part, whole=whole):
                self.assertEqual(render.whole_share(part, whole), said)

    def test_the_swap_of_a_laptop(self):
        snapshot = shared_snapshot(EQUIPOS / "ryzen5-2500u")
        memory = snapshot.system.memory
        self.assertEqual(memory.swap_used_percent, 0.5)
        said = _("sys.value.pct").format(valor=render.size(memory.swap_used_bytes), pct="1")
        self.assertIn(said, textos_de(page(MemoryPage, snapshot)))
        self.assertIn(said, cli.dump(snapshot, cli.Style(False)))


class TestTheBatterysPower(unittest.TestCase):
    def test_its_tile_and_the_runtime_s_say_the_same(self):
        snapshot = shared_snapshot(EQUIPOS / "i5-1135g7")
        for watts, said in ((13.94, "14"), (9.96, "10"), (7.62, "7.6"), (0.44, "0.4")):
            with self.subTest(watts=watts):
                battery = dataclasses.replace(snapshot.batteries[0], power_w=watts)
                whole = page(BatteryPage, dataclasses.replace(snapshot, batteries=(battery,)))
                [shown] = whole.findChildren(_SeccionBateria)
                self.assertEqual(shown.potencia.value.text(), said)
                self.assertEqual(shown.autonomia.detail.text(), _("bat.atrate").format(w=said))


if __name__ == "__main__":
    unittest.main()
