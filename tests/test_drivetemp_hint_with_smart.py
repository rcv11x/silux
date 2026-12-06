"""With permissions, a SATA disk's temperature comes from its diagnosis: the
drivetemp notice then says what loading it still gives, which is that
temperature without permissions, and no longer that the temperature is
missing. Until every SATA disk has one, it keeps saying what it said.

A Celeron G3900 with two SATA disks, a Crucial SSD and a Toshiba HDD, read
23 °C and 27 °C from SMART and still said «Loading drivetemp you would have
the SATA disks' temperature».
"""

import unittest
from unittest import mock

from silux import volcado
from silux.i18n import _
from tests import qt
from tests.interval import second_snapshot
from tests.test_equipos import EQUIPOS
from tests.test_smart import tabla_ata

DUMP = EQUIPOS / "celeron-g3900-kernel7"
# Their diagnosis as the report read it: (id, normalized, raw). The HDD's 194
# packs its lowest and highest, as smartctl shows it: 27 °C, min 19, max 50.
DIAGNOSIS = {
    "sda": [(9, 100, 1_458), (12, 100, 592), (194, 77, 23)],
    "sdb": [(9, 100, 5_274), (12, 100, 2_158), (194, 222, 27 | 19 << 16 | 50 << 32)],
}


def snapshot(diagnosis=None):
    """The dump's sample; with `diagnosis`, the helper connected and answering
    each disk's SMART with it."""
    from silux.collector import Collector
    from silux.providers.storage import Disks

    with volcado.mounted(DUMP):
        collector = Collector()
        try:
            if diagnosis is not None:
                client = mock.Mock()
                client.connected.return_value = True
                client.read_smart.side_effect = lambda name: (tabla_ata(diagnosis[name]), "ata")
                next(p for p in collector.providers if isinstance(p, Disks)).client = client
            return second_snapshot(collector)
        finally:
            collector.close()


def drivetemp(photo):
    return next(h for h in photo.driver_hints if h.module == "drivetemp")


class TestTheHint(unittest.TestCase):
    def test_without_permissions_it_offers_the_temperature(self):
        photo = snapshot()
        self.assertEqual({d.name: d.temp_c for d in photo.disks}, {"sda": None, "sdb": None})
        self.assertEqual(drivetemp(photo).provides, _("prov.hint.drivetemp"))

    def test_with_every_temperature_read_it_offers_it_without_permissions(self):
        photo = snapshot(DIAGNOSIS)
        self.assertEqual({d.name: d.temp_c for d in photo.disks}, {"sda": 23.0, "sdb": 27.0})
        self.assertEqual(drivetemp(photo).provides,
                         _("prov.hint.drivetemp.without_permissions"))

    def test_a_disk_still_without_one_keeps_it_as_it_was(self):
        photo = snapshot({"sda": DIAGNOSIS["sda"], "sdb": DIAGNOSIS["sdb"][:2]})
        self.assertEqual({d.name: d.temp_c for d in photo.disks}, {"sda": 23.0, "sdb": None})
        self.assertEqual(drivetemp(photo).provides, _("prov.hint.drivetemp"))


class TestOnTheOpenPage(unittest.TestCase):
    """Granting permissions with Storage open changes its notice there."""

    def test_storage(self):
        from PySide6.QtWidgets import QLabel

        from silux.settings import Preferences
        from silux.ui import theme
        from silux.ui.pages.storage import StoragePage

        app = qt.app()
        page = StoragePage(theme.palette_for(app, "dark"), Preferences())
        self.addCleanup(page.deleteLater)

        def body():
            [notice] = page.module_notices.notices()
            return notice.findChild(QLabel, "NoticeBody").text()

        page.apply(snapshot())
        before = body()
        page.apply(snapshot(DIAGNOSIS))
        app.processEvents()
        self.assertIn(_("prov.hint.drivetemp"), before)
        self.assertIn(_("prov.hint.drivetemp.without_permissions"), body())


if __name__ == "__main__":
    unittest.main()
