"""A GPU's power wears a padlock only if permissions would bring it.

Graphics put the usage's padlock on the power too: «Consumo: (necesita
permisos)» on a Core 2's chipset GMA, with no RAPL to read, and on a
UHD 630 whose energy counter doesn't move, where the page's own note says it
can't be read here. Home decided apart, and right. Both ask
`Snapshot.gpu_power_lock` now.

And a chipset GPU was said to be «dentro del procesador».
"""

import unittest

from silux.i18n import _
from tests.per_dump import per_dump
from tests.test_equipos import EQUIPOS, shared_snapshot


def _pages(snapshot) -> tuple[str, str]:
    from silux.ui import full_report
    from tests import qt

    qt.app()
    return (full_report.build(snapshot, sections=["graficos"]),
            full_report.build(snapshot, sections=["inicio"]))


class TestEveryDump(unittest.TestCase):
    pass


def _check(self, folder):
    from tests.screens import section

    snapshot = shared_snapshot(folder)
    if not snapshot.gpus:
        return
    # The two pages as the dump's reference has them (`tests/screens.py`).
    graphics, home = section(folder, "Gráficos"), section(folder, "Inicio")
    locked = f"- {_('gpu.tile.power')}: ({_('report.locked')})"
    any_lock = any(snapshot.gpu_power_lock(i) is not None for i in range(len(snapshot.gpus)))
    self.assertIs(locked in graphics, any_lock)
    working = snapshot.gpu_power_lock(snapshot.working_gpu) is not None
    home_says = (_("home.gpu.locked") in home or _("home.gpu.locked.power") in home)
    self.assertIs(home_says, working)


per_dump(TestEveryDump, "power_lock_said_alike", _check)


class TestTheChipsetGma(unittest.TestCase):

    def setUp(self):
        self.snapshot = shared_snapshot(EQUIPOS / "celeron-560")

    def test_no_padlock_on_its_power(self):
        self.assertIsNone(self.snapshot.gpu_power_lock(0))
        graphics, _home = _pages(self.snapshot)
        self.assertNotIn(f"- {_('gpu.tile.power')}: ({_('report.locked')})", graphics)

    def test_in_the_chipset(self):
        gpu = self.snapshot.gpus[0]
        self.assertEqual(gpu.built_in, "chipset")
        self.assertIsNone(gpu.package_temp_c)
        graphics, _home = _pages(self.snapshot)
        self.assertIn(_("gpu.temp.chipset.note"), graphics)
        self.assertNotIn(_("gpu.temp.none.note"), graphics)


if __name__ == "__main__":
    unittest.main()
