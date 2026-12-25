"""A counter of gigabytes isn't a disk's faults.

On almost any SATA disk 198 counts sectors it couldn't read and 199
transfers that arrived wrong. On the Barefoot drives of OCZ they are the GiB
read and written, and a Vertex 460 in good health was one to back up now.
drivedb.h says it in the name it gives the attribute. The tables are made
with those names: no report nor dump has one of these drives.
"""

import unittest

from silux import disk_health, drivedb, render, smart
from silux.i18n import _
from tests.test_smart import tabla_ata

VERTEX = [(5, 100, 0), (9, 100, 9_000), (12, 100, 800), (187, 100, 0), (197, 100, 0),
          (198, 100, 18_432), (199, 100, 10_240), (233, 95, 95)]


def health(attributes, model, firmware="1.0"):
    return smart.parse(tabla_ata(attributes), "ata", model=model, firmware=firmware)


def level(attributes, model, firmware="1.0"):
    return disk_health.verdict(health(attributes, model, firmware)).level


class TestWhatIsNoFault(unittest.TestCase):

    def test_the_gigabytes_of_a_barefoot(self):
        for model in ("OCZ-VERTEX460", "OCZ-VECTOR", "OCZ-VERTEX450"):
            with self.subTest(model=model):
                vertex = health(VERTEX, model)
                self.assertEqual(vertex.no_fault_attributes, (198, 199))
                self.assertIsNone(vertex.uncorrectable_sectors)
                self.assertEqual(disk_health.verdict(vertex).level, disk_health.FINE)

    def test_its_table_doesnt_call_them_faults_either(self):
        rows = dict(render.smart_rows(health(VERTEX, "OCZ-VERTEX460")))
        for number in (198, 199):
            self.assertIn(f"{number} · {_('smart.attr.other')}", rows)
        # The figure stays: it is the disk's.
        self.assertIn(render.thousands(18_432), rows[f"198 · {_('smart.attr.other')}"])
        self.assertIn(f"197 · {_('smart.attr.197')}", rows)

    def test_a_barefoot_that_does_fail_is_still_said(self):
        """Its 5 and its 197 («Total_Unc_Read_Failures») count faults."""
        for attribute in (5, 197):
            with self.subTest(attribute=attribute):
                failing = [(a, n, 3 if a == attribute else raw) for a, n, raw in VERTEX]
                self.assertNotEqual(level(failing, "OCZ-VERTEX460"), disk_health.FINE)

    def test_any_other_disk_keeps_its_faults(self):
        """Known with the usual names, or not known at all."""
        for model in ("Samsung SSD 860 EVO 500GB", "WDC WD10EZEX-08WN4A0", "A DISK NOBODY KNOWS",
                      None):
            with self.subTest(model=model):
                self.assertEqual(health(VERTEX, model).no_fault_attributes, ())
                self.assertEqual(health(VERTEX, model).uncorrectable_sectors, 18_432)
                self.assertNotEqual(level(VERTEX, model), disk_health.FINE)


class TestTheNames(unittest.TestCase):

    def _row(self, presets):
        source = '{ "A family", "MODEL", "", "", "%s" },' % presets
        return drivedb.table(source)[0]

    def test_a_name_that_counts_faults_stays_one(self):
        for name in ("Uncor_Read_Error_Ct", "Offline_UErr_Media_Scan", "Uncorrectable_Sector_Ct",
                     "Read_Failure_Blk_Ct", "Total_Unc_Read_Failures", "ECC_Error_Count",
                     "A_Name_Of_Tomorrow"):
            with self.subTest(name=name):
                self.assertNotIn("no_fault", self._row(f"-v 197,raw48,{name} -v 198,raw48,{name}"))

    def test_only_the_attributes_taken_for_a_fault(self):
        row = self._row("-v 197,raw48,Not_In_Use -v 200,raw48,Not_In_Use "
                        "-v 241,raw48,Host_Writes_GiB")
        self.assertEqual(row["no_fault"], [197])

    def test_the_families_silux_carries(self):
        """drivedb.h r6366's, and no more."""
        found = {f.name: f.no_fault for f in drivedb._compiled(_carried()) if f.no_fault}
        self.assertEqual(found, {
            "Phison Driven SSDs": (197,), "Phison Driven OEM SSDs": (197,),
            "Indilinx Barefoot based SSDs": (198, 199),
            "Indilinx Barefoot 3 based SSDs": (198, 199),
            "OCZ Intrepid 3000 SSDs": (198, 199),
            "JMicron/Maxiotek based SSDs": (187,),
            "SMART Modular Technologies mSATA XL+ SLC SSDs": (197, 198)})


def _carried():
    import json
    return json.loads(drivedb.TABLE.read_text(encoding="utf-8"))["drives"]


if __name__ == "__main__":
    unittest.main()
