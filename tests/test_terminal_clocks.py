"""The terminal's Clocks say what the window's say.

On a Ryzen 7 5800X3D the terminal gave «Máxima (silicio) 4.55 GHz × 45.5»,
the kernel's worked-out ceiling, where the window gives AMD's «4.50 GHz ·
según AMD» (`render.silicon_ceiling`); and «Driver amd-pstate-epp ·
performance · performance», with nothing saying which was the governor and
which the energy preference.
"""

import unittest

from silux import cli, render
from silux.i18n import _
from tests.architecture import is_x86
from tests.per_dump import per_dump
from tests.test_equipos import shared_snapshot, volcados


def rows(text: str, label: str) -> list[str]:
    """The values of the rows called `label` in each Clocks block, in order
    (a graphics card has its own «Driver»)."""
    found, in_clocks = [], False
    for line in text.splitlines():
        if line.startswith(("┌─", "├─", "└─")):
            in_clocks = line.startswith("├─ Relojes")
        elif in_clocks and line[2:].startswith(label.ljust(cli.LABEL_WIDTH) + " "):
            found.append(line[2 + cli.LABEL_WIDTH + 1:])
    return found


class TestTheLabelsFit(unittest.TestCase):

    def test_every_label_fits_its_column(self):
        """Longer than the column, a label pushed its value out of line."""
        for key in ("cpu.clock.epp", "cpu.clock.base.tdp", "cpu.clock.maxsilicon",
                    "cpu.clock.governor", "cpu.clock.driver"):
            with self.subTest(key=key):
                self.assertLessEqual(len(_(key)), cli.LABEL_WIDTH)


class TestTheTerminalClocks(unittest.TestCase):

    def _clocks(self, folder):
        """Maximum (silicon) as the window gives it, and the driver, the
        governor and the energy preference each in its named row."""
        snapshot = shared_snapshot(folder)
        text = cli.dump(snapshot, cli.Style(enabled=False))
        types = snapshot.cpu.types
        # No table has an ARM's, nor its driver an energy preference to give:
        # there is no row for either.
        self.assertEqual(
            rows(text, _("cpu.clock.maxsilicon")),
            [render.silicon_ceiling(t, render.has_top_ceiling(types, t))[0] for t in types]
            if is_x86(snapshot) else [])
        self.assertEqual(rows(text, _("cpu.clock.driver")),
                         [t.clocks.driver or render.DASH for t in types])
        self.assertEqual(rows(text, _("cpu.clock.governor")),
                         [t.clocks.governor or render.DASH for t in types])
        self.assertEqual(rows(text, _("cpu.clock.epp")),
                         [t.clocks.energy_preference or render.DASH for t in types]
                         if is_x86(snapshot) else [])


per_dump(TestTheTerminalClocks, "clocks", TestTheTerminalClocks._clocks)


class TestTheTopCeiling(unittest.TestCase):

    def test_only_the_type_with_the_highest_ceiling(self):
        """AMD's sheet gives the boost of the fastest cores: on a hybrid, a
        Zen 5c's is lower and keeps its own (the window's rule)."""
        snapshot = shared_snapshot(next(f for f in volcados() if f.name == "ryzen-ai5-430"))
        top = [t.key for t in snapshot.cpu.types
               if render.has_top_ceiling(snapshot.cpu.types, t)]
        self.assertEqual(top, ["performance"])


if __name__ == "__main__":
    unittest.main()
