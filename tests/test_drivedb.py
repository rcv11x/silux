"""A SATA disk's life, by the attribute its family keeps it in (S1).

Silux took the life from the first of 231, 233, 177 and 202 a disk gave, as
if every maker meant the same by them. A WD Blue SATA with 112 of its 200 TB
written came out «Vida restante: 100 %»: in its family, 233 is
`NAND_GB_Written_TLC`, the gigabytes its flash wrote. Now a disk's family in
smartmontools' drivedb.h says which attribute holds its life; a disk whose
family drivedb.h doesn't know has none, and the page says why. The newer
drivedb.h of the two is used, Silux's or the system's, and which one is said.

The tables are the attributes each disk gave in its report.
"""

import dataclasses
import pathlib
import tempfile
import unittest

from silux import drivedb, render, smart
from silux.i18n import _
from tests.test_ata_life_left import a400_of_the_7800x3d
from tests.test_smart import tabla_ata

# JES9's WD Blue SATA 500 GB (firmware 401020WD): 241 at 103 948 GiB written.
WD_BLUE = [(5, 100, 0), (9, 100, 35_039), (12, 100, 4_686), (165, 100, 1_186_150_164_635),
           (166, 100, 99), (167, 100, 53), (168, 100, 179), (169, 100, 361),
           (230, 20, 22_329_791_222_863), (232, 100, 100), (233, 100, 78_548),
           (234, 100, 123_088), (241, 253, 103_948), (242, 253, 148_294)]
# The i7-4790's two SSDs on Silicon Motion controllers, each with its 177 at
# 100 and its 169 at 93 and 100 in the raw half.
SMI_512 = [(9, 100, 8_830), (12, 100, 889), (167, 100, 361), (168, 100, 5_050),
           (169, 100, 93), (177, 100, 0), (232, 100, 100), (241, 100, 1_342_026)]
SMI_1T = [(9, 100, 2_882), (12, 100, 648), (167, 100, 24), (168, 100, 5_050),
          (169, 100, 100), (177, 100, 0), (232, 100, 100), (241, 100, 258_519)]
# A tester's Crucial BX500 240 GB: 202 at 99 normalized, 1 % used in the raw.
BX500 = [(1, 100, 0), (5, 100, 0), (9, 100, 1_580), (12, 100, 447), (173, 99, 12),
         (202, 99, 1), (246, 100, 2_116_717_182), (247, 100, 66_147_411)]


def health(attributes, model, firmware):
    return smart.parse(tabla_ata(attributes), "ata", model=model, firmware=firmware)


class TestTheFamilyDecides(unittest.TestCase):

    def test_a_wd_blue_has_no_life_in_its_233(self):
        wd = health(WD_BLUE, "WDC  WDS500G2B0A-00SM50", "401020WD")
        self.assertIsNone(wd.life_left_percent)
        # Its family is known, and none of what it publishes is known to be
        # its life. Its 230,
        # «Media_Wearout_Indicator» in drivedb.h, is a bit field printed in
        # hex, whose normalized 20 isn't its life (drives almost new read 1,
        # smartmontools ticket #1620).
        self.assertFalse(wd.life_family_unknown)
        self.assertIsNone(wd.life_left_disputed)
        # So it's Silux that can't tell, not the drive that says nothing.
        said = render.disk_life_missing(wd)
        self.assertIn("Silux", said)
        self.assertNotIn("no publica", said)
        self.assertNotRegex(said, r"\d")

    def test_two_silicon_motion_ssds_drivedb_doesnt_know(self):
        # Neither model is in a family of drivedb.h: the «Silicon Motion
        # based OEM SSDs» want the model and the firmware.
        for table, model, firmware in ((SMI_512, "FTM51N325H", "X0108A0"),
                                       (SMI_1T, "FTM1TN325H", "W0825A0")):
            with self.subTest(model=model):
                disk = health(table, model, firmware)
                self.assertIsNone(disk.life_left_percent)
                self.assertTrue(disk.life_family_unknown)

    def test_a_crucial_keeps_it_in_its_202(self):
        crucial = health(BX500, "CT240BX500SSD1", "M6CR056")
        self.assertEqual(crucial.life_left_percent, 99)
        self.assertEqual(crucial.life_source[0], "silux")

    def test_without_a_model_nothing_is_known(self):
        # Behind a USB bridge that doesn't pass it: neither a figure nor the
        # family's note, since it isn't the family that is missing.
        disk = health(BX500, None, None)
        self.assertIsNone(disk.life_left_percent)
        self.assertFalse(disk.life_family_unknown)

    def test_a_model_the_november_copy_added(self):
        # drivedb/8.0 of 29 November 2026 (r6366) added this PNY to the
        # «Silicon Motion based OEM SSDs», model and firmware; the copy of
        # September didn't know it.
        pny = health([(9, 100, 120), (169, 100, 100)], "PNY 500GB SATA SSD", "Y0625A0")
        self.assertFalse(pny.life_family_unknown)

    def test_a_family_that_names_none_takes_drivedbs_default(self):
        # A Samsung PM871's family leaves 233 to DEFAULT's name,
        # «Media_Wearout_Indicator»: its life.
        samsung = health([(9, 100, 1), (233, 98, 16_539_537)], "SAMSUNG MZ7LN256HAJQ-000L7", "")
        self.assertEqual(samsung.life_left_percent, 98)


class TestTheTableItComesFrom(unittest.TestCase):

    def test_silux_carries_its_revision(self):
        self.assertEqual(drivedb.database().origin, "silux")
        self.assertEqual(drivedb.database().revision, 6366)

    def test_both_version_lines(self):
        self.assertEqual(drivedb.version(
            '{ "VERSION: 8.0/6293 2026-09-09 11:17:15 +0000 76e88dac82ba",'), (6293, "2026-09-09"))
        self.assertEqual(drivedb.version(
            '{ "VERSION: 7.5 $Id: drivedb.h 5706 2025-04-27 16:54:06Z chrfranke $",'),
            (5706, "2025-04-27"))
        self.assertIsNone(drivedb.version('{ "DEFAULT", "-", "-", "Default settings", "" },'))

    def test_which_raw_halves_count_the_life_used(self):
        """By the name («…_Used»), or by the family's line where the name
        says what is left; never DEFAULT's 177 and 233."""
        used = {row["family"]: row.get("used", []) for row in drivedb.table(USED_SOURCE)}
        self.assertEqual(used["By its name"], [202])
        self.assertEqual(used["Crucial/Micron Client SSDs"], [202])
        self.assertEqual(used["Left by its name"], [])

    def test_and_the_carried_table_says_so(self):
        crucial = drivedb.database().family("CT120BX500SSD1", "M6CR013")
        self.assertEqual(crucial.raw_used, (202,))
        samsung = drivedb.database().family("Samsung SSD 870 EVO 500GB", "SVT02B6Q")
        self.assertEqual(samsung.raw_used, ())


# Three families: one whose 202 says the life used by its name, Crucial's
# whose line says it, and one whose 202 is only what is left.
USED_SOURCE = r'''
  { "DEFAULT",
    "-", "-",
    "Default settings",
    "-v 177,raw48,Wear_Leveling_Count,SSD "
    "-v 233,raw48,Media_Wearout_Indicator,SSD "
  },
  { "By its name",
    "USED-1",
    "", "",
    "-v 202,raw48,Perc_Rated_Life_Used "
  },
  { "Crucial/Micron Client SSDs",
    "CT120BX500SSD1",
    "", "",
    "-v 202,raw48,Percent_Lifetime_Remain " // norm = max(100-raw,0); raw = percent_lifetime_used
  },
  { "Left by its name",
    "LEFT-1",
    "", "",
    "-v 202,raw48,Percent_Lifetime_Remain "
  },
'''


# A newer system drivedb.h, as update-smart-drivedb would leave it, whose
# one family knows the i7-4790's 512 GB disk and its 169.
NEWER = r'''
  { "VERSION: 8.0/6400 2026-12-01 10:00:00 +0000 0123456789ab",
    "-", "-",
    "Version information",
    ""
  },
  { "DEFAULT",
    "-", "-",
    "Default settings",
    "-v 177,raw48,Wear_Leveling_Count,SSD "
    "-v 233,raw48,Media_Wearout_Indicator,SSD "
  },
  { "Silicon Motion based SSDs, a later entry",
    "FTM(51|1T)N325H",
    "",
    "",
    "-v 169,raw48,Remaining_Lifetime_Perc "
    "-v 241,raw48,Host_Writes_32MiB "
  },
'''
OLDER = NEWER.replace("8.0/6400 2026-12-01", "7.5/5706 2025-04-27")


class TestTheSystemsCopy(unittest.TestCase):

    def _system(self, text):
        folder = pathlib.Path(tempfile.mkdtemp(prefix="silux-drivedb-"))
        path = folder / "drivedb.h"
        path.write_text(text, encoding="utf-8")
        before = drivedb.SYSTEM_PATHS

        def back():
            drivedb.SYSTEM_PATHS = before
            drivedb.database.cache_clear()
        self.addCleanup(back)
        drivedb.SYSTEM_PATHS = (str(path),)
        drivedb.database.cache_clear()

    def test_a_newer_one_is_used_and_said(self):
        self._system(NEWER)
        disk = health(SMI_1T, "FTM1TN325H", "W0825A0")
        self.assertEqual(disk.life_left_percent, 100)
        self.assertEqual(disk.life_source, ("system", 6400))
        self.assertEqual(render.disk_life(disk),
                         "100 % · " + _("storage.life.source.system").format(revision=6400))

    def test_where_the_two_halves_disagree_there_is_no_figure(self):
        # Its 169 at 100 normalized and 93 raw: which one is the life
        # isn't known.
        self._system(NEWER)
        disk = health(SMI_512, "FTM51N325H", "X0108A0")
        self.assertIsNone(disk.life_left_percent)
        self.assertEqual(disk.life_left_disputed, (100, 93))

    def test_an_older_one_is_not(self):
        self._system(OLDER)
        disk = health(SMI_1T, "FTM1TN325H", "W0825A0")
        self.assertTrue(disk.life_family_unknown)
        crucial = health(BX500, "CT240BX500SSD1", "M6CR056")
        self.assertEqual(crucial.life_source, ("silux", 6366))

    def test_one_without_a_version_line_is_not(self):
        self._system(NEWER.replace("VERSION: 8.0/6400 2026-12-01 10:00:00 +0000 0123456789ab",
                                   "Version information"))
        self.assertEqual(drivedb.database().origin, "silux")


class TestOnThePage(unittest.TestCase):

    def _footer(self, disk_health):
        from silux.model import CpuInfo, Snapshot
        from silux.settings import Preferences
        from silux.ui import theme
        from silux.ui.pages.storage import StoragePage
        from tests import qt

        app = qt.app()
        disk = dataclasses.replace(a400_of_the_7800x3d(), health=disk_health)
        page = StoragePage(theme.palette_for(app, "dark"), Preferences())
        self.addCleanup(lambda: qt.close_and_delete(page))
        page.apply(Snapshot(monotonic_ns=0, cpu=CpuInfo(), disks=(disk,)))
        app.processEvents()
        card = page._cards["sda"]
        # Why there's no life, on its «—».
        return card.grid, card.grid._values[_("storage.field.life")].toolTip()

    def test_an_unknown_family_says_why_there_is_no_life(self):
        grid, footer = self._footer(health(SMI_512, "FTM51N325H", "X0108A0"))
        self.assertEqual(grid._values[_("storage.field.life")].full_text(), "—")
        self.assertIn(_("storage.na.life.family"), footer)

    def test_the_note_names_smartmontools_database(self):
        # The author's text (14 December): «drivedb.h» and «family» meant
        # nothing to whoever reads the page; smartmontools' database does.
        from silux import i18n

        self.addCleanup(i18n.set_language, i18n.current())
        for language, said in (
                ("es", "Este modelo no está en la base de datos de smartmontools: "
                       "no se sabe qué atributo guarda su vida."),
                ("en", "This model isn't in smartmontools' drive database, so it's "
                       "not known which attribute holds its remaining life.")):
            i18n.set_language(language)
            self.assertEqual(_("storage.na.life.family"), said)

    def test_the_source_names_the_database_not_its_file(self):
        # The author's texts (14 December): smartmontools' database, whose
        # copy, and its revision; «drivedb.h» said nothing to whoever reads
        # the page. A row's «según» is «from» in English (the glossary).
        from silux import i18n

        self.addCleanup(i18n.set_language, i18n.current())
        for language, silux_s, system_s in (
                ("es", "según la base de datos de smartmontools (copia de Silux, r{revision})",
                 "según la base de datos de smartmontools (copia del sistema, r{revision})"),
                ("en", "from smartmontools' drive database (Silux's copy, r{revision})",
                 "from smartmontools' drive database (the system's copy, r{revision})")):
            i18n.set_language(language)
            self.assertEqual(_("storage.life.source.silux"), silux_s)
            self.assertEqual(_("storage.life.source.system"), system_s)

    def test_a_known_family_says_which_drivedb(self):
        grid, _footer = self._footer(health(BX500, "CT240BX500SSD1", "M6CR056"))
        self.assertEqual(grid._values[_("storage.field.life")].text(),
                         "99 % · " + _("storage.life.source.silux").format(revision=6366))


if __name__ == "__main__":
    unittest.main()
