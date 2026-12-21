"""Which half of a SATA SSD's life attribute holds the life left, and how
the other half has to agree.

Most drives keep it in the normalized value. Kingston's Phison drives keep
231's in the raw one and the wear used in the normalized: both are 0 to 100
and the numbers alone don't say which is which. Where drivedb.h says the raw
half counts the life used, the two add up to 100. The tables are the
attributes each drive gave in its report, built as the specification lays
them out.
"""

import unittest

from silux import disk_health, smart
from tests.test_smart import tabla_ata

# A Kingston A400 480 GB with a Phison S11 (firmware SBFKB1E1), as its
# `smartctl -x` lists it: 13.2 TB written, 52 erases per block on average.
# Left out, the three smartctl shows reformatted (170, 173 and 194): their
# raw bytes aren't in its output.
PHISON_A400 = [(1, 0, 0), (9, 100, 10_804), (12, 100, 4_012), (148, 100, 0),
               (149, 100, 0), (167, 100, 0), (168, 100, 0), (169, 100, 29),
               (172, 100, 0), (181, 100, 0), (182, 100, 0), (187, 100, 0),
               (192, 100, 385), (196, 100, 0), (199, 100, 0), (218, 100, 0),
               (231, 6, 94), (233, 100, 17_712), (241, 100, 12_282),
               (242, 100, 14_558), (244, 100, 52), (245, 100, 64), (246, 100, 796_416)]
# The same drive's Device Statistics, page 7: «Percentage Used Endurance
# Indicator», the standard's own wear figure.
PHISON_A400_PERCENTAGE_USED = 5
# Another A400, firmware J4.3, where both halves say the same.
AGREEING_A400 = [(9, 100, 9_927), (231, 58, 58), (233, 100, 106_370),
                 (241, 100, 68_446), (242, 100, 134_816)]
# A Netac SSD 240GB: the same two figures the other way round.
NETAC = [(9, 100, 3_000), (231, 72, 28)]


def health(attributes, model, firmware=None, vendor=None):
    return smart.parse(tabla_ata(attributes), "ata", vendor=vendor, model=model,
                       firmware=firmware)


class TestLifeLeft(unittest.TestCase):

    def test_kingston_with_phison_keeps_it_in_the_raw_value(self):
        a400 = health(PHISON_A400, "KINGSTON SA400S37480G", "SBFKB1E1", "Kingston")
        self.assertEqual(a400.life_left_percent, 94)
        self.assertIsNone(a400.life_left_disputed)

    def test_and_it_agrees_with_the_standards_indicator(self):
        """Its Device Statistics say 5 % used: the raw value's 94 % left,
        give or take the point each rounds; the normalized 6 would be 94 % used."""
        a400 = health(PHISON_A400, "KINGSTON SA400S37480G", "SBFKB1E1", "Kingston")
        self.assertLessEqual(abs(a400.percentage_used - PHISON_A400_PERCENTAGE_USED), 1)

    def test_so_it_is_not_a_drive_to_watch(self):
        a400 = health(PHISON_A400, "KINGSTON SA400S37480G", "SBFKB1E1", "Kingston")
        self.assertEqual(disk_health.verdict(a400).level, disk_health.FINE)

    def test_when_both_halves_agree_any_drive_gives_it(self):
        a400 = health(AGREEING_A400, "KINGSTON SA400S37480G", "J4.3", "Kingston")
        self.assertEqual(a400.life_left_percent, 58)

    def test_two_figures_that_disagree_give_none(self):
        # The whole model (udev's) and its family, but the firmware as sysfs
        # cuts it, 4 characters: whether it is Kingston's Phison one isn't
        # known, and its 231 gives two figures.
        a400 = health(PHISON_A400, "KINGSTON SA400S37480G", "B1E1", "Kingston")
        self.assertIsNone(a400.life_left_percent)
        self.assertEqual(a400.life_left_disputed, (6, 94))

    def test_the_cut_identity_is_not_enough_to_know_the_family(self):
        # sysfs keeps 16 characters of the model and 4 of the firmware: no
        # family of drivedb.h matches, and so no life (S1).
        a400 = health(PHISON_A400, "KINGSTON SA400S3", "B1E1", "Kingston")
        self.assertIsNone(a400.life_left_percent)
        self.assertIsNone(a400.life_left_disputed)
        self.assertTrue(a400.life_family_unknown)

    def test_a_disk_no_family_knows_has_none(self):
        # A Netac SSD 240GB: drivedb.h has no family for it, and its 231
        # gave two figures the other way round.
        netac = health(NETAC, "Netac SSD 240GB", "546")
        self.assertIsNone(netac.life_left_percent)
        self.assertTrue(netac.life_family_unknown)

    def test_the_other_wear_attributes_stay_in_the_normalized_value(self):
        # A Samsung's 233: normalized 98, raw a counter in the millions. Its
        # whole model, as udev gives it: sysfs cuts it to «SAMSUNG MZ7LN256».
        samsung = health([(9, 100, 1), (233, 98, 16_539_537)], "SAMSUNG MZ7LN256HAJQ-000L7")
        self.assertEqual(samsung.life_left_percent, 98)


# A tester's Crucial BX500 120 GB (firmware M6CR013), every attribute its
# report listed but the temperature: 31.1 TB written (246) of the 40 TB
# Crucial rates it for, and a 202 of 75 in both halves.
WORN_BX500 = [(1, 100, 0), (5, 100, 0), (9, 100, 14_542), (12, 100, 5_507),
              (171, 100, 0), (172, 100, 0), (173, 100, 388), (174, 100, 1_609),
              (180, 100, 100), (183, 100, 368), (184, 100, 0), (187, 100, 0),
              (196, 100, 0), (197, 100, 0), (198, 100, 0), (199, 100, 64),
              (202, 75, 75), (206, 100, 0), (210, 100, 0), (246, 100, 60_837_041_131),
              (247, 100, 1_901_157_535), (248, 100, 2_186_806_800)]


class TestEachWayOfCounting(unittest.TestCase):
    """Each way drivedb.h says a family keeps its life, with the check the
    two halves get. The 231 in either half and Kingston's raw value are in
    `TestLifeLeft`."""

    def test_the_normalized_half_alone_beside_a_counter(self):
        # A Samsung 870 EVO's 177, «Wear_Leveling_Count» by DEFAULT: the life
        # left in the normalized half, its blocks' erases in the raw one.
        samsung = health([(9, 100, 9_000), (177, 97, 52)], "Samsung SSD 870 EVO 500GB",
                         "SVT02B6Q", "Samsung")
        self.assertEqual(samsung.life_left_percent, 97)

    def test_and_above_100_it_is_no_percentage(self):
        samsung = health([(9, 100, 9_000), (177, 200, 52)], "Samsung SSD 870 EVO 500GB",
                         "SVT02B6Q", "Samsung")
        self.assertIsNone(samsung.life_left_percent)
        self.assertIsNone(samsung.life_left_disputed)

    def test_the_raw_half_counts_it_used_by_the_familys_line(self):
        # Crucial's 202 is named «Percent_Lifetime_Remain», and its line in
        # drivedb.h says the raw half is the life used: 99 and 1 add up.
        crucial = health([(9, 100, 1_580), (202, 99, 1)], "CT240BX500SSD1", "M6CR056")
        self.assertEqual(crucial.life_left_percent, 99)

    def test_and_two_that_dont_add_up_give_none(self):
        """The worn BX500: 75 in both halves, 75 % left by one and 25 % by
        the other. Neither is shown, and the note says both."""
        crucial = health(WORN_BX500, "CT120BX500SSD1", "M6CR013", "Crucial")
        self.assertIsNone(crucial.life_left_percent)
        self.assertEqual(crucial.life_left_disputed, (75, 25))

    def test_the_raw_half_counts_it_used_by_its_name(self):
        # An m4's 202, «Perc_Rated_Life_Used»: the name says the raw half
        # counts the life used.
        m4 = health([(9, 100, 20_000), (202, 95, 5)], "M4-CT256M4SSD2", "0309")
        self.assertEqual(m4.life_left_percent, 95)
        worn = health([(9, 100, 20_000), (202, 95, 95)], "M4-CT256M4SSD2", "0309")
        self.assertIsNone(worn.life_left_percent)
        self.assertEqual(worn.life_left_disputed, (95, 5))

    def test_past_its_rated_life_the_raw_half_says_nothing_is_left(self):
        # drivedb.h's «norm = max(100-raw,0)»: 130 % used is none left.
        crucial = health([(9, 100, 30_000), (202, 0, 130)], "CT240BX500SSD1", "M6CR056")
        self.assertEqual(crucial.life_left_percent, 0)


def a400_of_the_7800x3d():
    """The dump's A400 as the disks provider reads it, with the helper
    answering the attribute table of its report."""
    from unittest import mock

    from silux import volcado
    from silux.providers import storage
    from silux.providers.base import Draft
    from tests.test_equipos import EQUIPOS

    client = mock.Mock()
    client.connected.return_value = True
    client.read_smart.return_value = (tabla_ata(PHISON_A400), "ata")
    with volcado.mounted(EQUIPOS / "7800x3d"):
        draft = Draft()
        storage.Disks(client=client).collect(draft)
    return next(d for d in draft.disks if d.name == "sda")


class TestOnTheDump(unittest.TestCase):

    def test_the_whole_firmware_reaches_the_rule(self):
        self.assertEqual(a400_of_the_7800x3d().health.life_left_percent, 94)

    def test_a_disputed_figure_is_said_under_the_drive(self):
        import dataclasses

        from silux.i18n import _
        from silux.model import CpuInfo, Snapshot
        from silux.settings import Preferences
        from silux.ui import theme
        from silux.ui.pages.storage import StoragePage
        from tests import qt

        app = qt.app()
        disk = a400_of_the_7800x3d()
        disputed = dataclasses.replace(disk, health=health(
            [(9, 100, 3_000), (231, 72, 28)], "KINGSTON SA400S37480G", "B1E1"))
        page = StoragePage(theme.palette_for(app, "dark"), Preferences())
        self.addCleanup(page.deleteLater)
        page.apply(Snapshot(monotonic_ns=0, cpu=CpuInfo(), disks=(disputed,)))
        app.processEvents()
        grid = page._cards["sda"].grid
        # «—», the why on hover (interfaz 1.6, D2), not a paragraph.
        life = grid._values[_("storage.field.life")]
        self.assertEqual(life.full_text(), "—")
        self.assertIn(_("storage.na.life.disputed").format(left=72, other=28), life.toolTip())

    def test_and_the_terminal_says_it_too(self):
        """Where the card's row is gone and its foot says why, the
        terminal's life row says the same, broken between words."""
        import dataclasses

        from silux import cli
        from silux.i18n import _
        from silux.model import CpuInfo, Snapshot

        disk = a400_of_the_7800x3d()
        cases = (
            (health([(9, 100, 3_000), (231, 72, 28)], "KINGSTON SA400S37480G", "B1E1"),
             _("storage.na.life.disputed").format(left=72, other=28)),
            (health([(9, 100, 3_000), (231, 72, 28)], "Netac SSD 240GB", "546"),
             _("storage.na.life.family")))
        for broken, why in cases:
            with self.subTest(why=why):
                snapshot = Snapshot(monotonic_ns=0, cpu=CpuInfo(),
                                    disks=(dataclasses.replace(disk, health=broken),))
                text = cli.dump(snapshot, cli.Style(enabled=False), ["storage"])
                self.assertIn(why, " ".join(text.split()))
                self.assertIn(_("storage.field.life"), text)

    def test_a_drive_with_its_life_has_no_why(self):
        from silux import cli
        from silux.i18n import _
        from silux.model import CpuInfo, Snapshot

        snapshot = Snapshot(monotonic_ns=0, cpu=CpuInfo(), disks=(a400_of_the_7800x3d(),))
        text = " ".join(cli.dump(snapshot, cli.Style(enabled=False), ["storage"]).split())
        self.assertIn("94 %", text)
        for why in (_("storage.na.life"), _("storage.na.life.family")):
            self.assertNotIn(why, text)


if __name__ == "__main__":
    unittest.main()
