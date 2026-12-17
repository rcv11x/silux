"""When an AMD processor came out: the month AMD's table gives for that exact
model, in the window, the terminal, the JSON and the report; nothing where
it gives none, rather than its family's or a sibling's."""

import importlib.util
import io
import json
import pathlib
import unittest
from contextlib import redirect_stderr, redirect_stdout
from unittest import mock

from silux import cli, db, i18n, render, report
from silux.i18n import _
from tests import screens
from tests.test_equipos import EQUIPOS, shared_snapshot

ROOT = pathlib.Path(__file__).resolve().parent.parent
_spec = importlib.util.spec_from_file_location("gen_cpu_db", ROOT / "tools" / "gen_cpu_db.py")
generator = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(generator)


def launched(brand: str):
    return db.amd_model(brand)["launched"]


class TestTheGenerator(unittest.TestCase):

    def test_every_shape_the_table_writes(self):
        for text, month in (("4/20/2022", "2022-04"), ("04/2020", "2020-04"),
                            ("9/16/25", "2025-09"), ("07/23/25", "2025-07"),
                            ("Q3 2016", "2016-Q3"), ("3Q 2016", "2016-Q3"), ("2Q18", "2018-Q2"),
                            ("Q217", "2017-Q2"), ("Q12021", "2021-Q1"), (None, None),
                            # With two, the earlier (the author, 14 December 2026).
                            ("Channel: 7/27/2017, OEM: 9/5/2016", "2016-09"),
                            ("Channel: 9/5/2016, OEM: Q1 2016", "2016-Q1")):
            with self.subTest(text=text):
                self.assertEqual(generator.amd_launch(text), month)

    def test_a_shape_it_doesnt_know_stops_it(self):
        for text in ("2022-04-20", "April 2022", "20/4/2022", "Q5 2020", "soon", "soon, later",
                     "Channel: , OEM: 9/5/2016"):
            with self.subTest(text=text), self.assertRaises(LookupError):
                generator.amd_launch(text)

    def test_a_correction_goes_once_the_table_is_right(self):
        model = "RYZEN AI 9 HX 370"
        self.assertEqual(generator.fixed_launch(model, "2025-07"), "2024-07")
        self.assertEqual(generator.fixed_launch(model, "2024-06"), "2024-06")
        self.assertEqual(generator.fixed_launch("RYZEN 7 5800X3D", "2022-04"), "2022-04")


class TestTheTable(unittest.TestCase):

    def test_the_exact_model_not_its_family(self):
        # Both Vermeer, both Cezanne.
        self.assertEqual(launched("AMD Ryzen 7 5800X3D 8-Core Processor"), "2022-04")
        self.assertEqual(launched("AMD Ryzen 7 5800X 8-Core Processor"), "2020-11")
        self.assertNotEqual(launched("AMD Ryzen 5 5600G with Radeon Graphics"),
                            launched("AMD Ryzen 5 5600GT with Radeon Graphics"))

    def test_the_ones_amd_s_table_has_a_year_late(self):
        """Where AMD's own documents say another year: the sources, in
        `AMD_LAUNCH_FIXES`."""
        self.assertEqual(launched("AMD Ryzen AI 9 HX 370 w/ Radeon 890M"), "2024-07")
        self.assertEqual(launched("AMD Ryzen AI 9 365 w/ Radeon 880M"), "2024-07")
        self.assertEqual(launched("AMD Ryzen AI 9 HX PRO 370 w/ Radeon 890M"), "2024-10")
        self.assertEqual(launched("AMD Ryzen 7 PRO 2700U w/ Radeon Vega Mobile Gfx"), "2018-05")
        # No release of AMD's names it: nothing, rather than a wrong year.
        self.assertIsNone(launched("AMD Ryzen AI 9 HX 375 w/ Radeon 890M"))

    def test_a_ryzen_1000_sold_again_on_zen_plus_has_no_date(self):
        """The 1600 «AF» says it is a 1600 too; its silicon is the 2000's."""
        brand = "AMD Ryzen 5 1600 Six-Core Processor"
        self.assertEqual(db.amd_launched(brand, 0x17, 0x01), "2017-04")
        self.assertIsNone(db.amd_launched(brand, 0x17, 0x08))
        # The 2000's own, on that silicon, keep theirs.
        self.assertEqual(db.amd_launched("AMD Ryzen 5 2600 Six-Core Processor", 0x17, 0x08),
                         launched("AMD Ryzen 5 2600 Six-Core Processor"))
        self.assertTrue(launched("AMD Ryzen 5 2600 Six-Core Processor"))

    def test_every_date_is_one_the_table_could_have(self):
        # Read on 17 December 2026: a later one is a date misread.
        for row in db.load()["amd_models"]:
            if row["launched"]:
                with self.subTest(model=row["model"]):
                    self.assertRegex(row["launched"], r"^20\d\d-(0[1-9]|1[0-2]|Q[1-4])$")
                    self.assertGreaterEqual(row["launched"][:4], "2006")
                    self.assertLessEqual(row["launched"][:4], "2027")


class TestWhereItShows(unittest.TestCase):

    def setUp(self):
        self.addCleanup(i18n.set_language, i18n.current())
        i18n.set_language("es")

    def test_the_four_places(self):
        snapshot = shared_snapshot(EQUIPOS / "5800x3d")
        said = "abril de 2022 · según AMD"
        self.assertEqual(render.cpu_launch(snapshot.cpu.types[0]), said)
        # The window, as the dump's reference has it.
        self.assertIn(said, screens.section("5800x3d", "CPU"))
        # The short report, in Spanish whatever the window speaks.
        with i18n.speaking("en"):
            self.assertIn(f"- Lanzamiento: {said}", report._processor(snapshot))
        # The terminal and its JSON.
        with i18n.speaking(i18n.TERMINAL):
            view = cli.dump(snapshot, cli.Style(enabled=False), ["cpu"])
        self.assertRegex(view, r"\n  Launched\s+April 2022 · per AMD\n")
        collector = mock.MagicMock()
        collector.sample.return_value = collector.snapshot.return_value = snapshot
        out = io.StringIO()
        with mock.patch.object(cli, "Collector", return_value=collector), \
                redirect_stdout(out), redirect_stderr(io.StringIO()):
            self.assertEqual(cli.main(["-j"]), 0)
        self.assertEqual(json.loads(out.getvalue())["cpu"]["types"][0]["launched"], "2022-04")

    def test_a_quarter(self):
        import dataclasses

        base = shared_snapshot(EQUIPOS / "5800x3d").cpu.types[0]
        quarter = dataclasses.replace(base, launched="2016-Q3")
        self.assertEqual(render.cpu_launch(quarter), "tercer trimestre de 2016 · según AMD")
        with i18n.speaking("en"):
            self.assertEqual(render.cpu_launch(quarter), "Q3 2016 · per AMD")
        # A hypervisor passes the host's name on: not looked up.
        self.assertIsNone(render.cpu_launch(
            dataclasses.replace(quarter, in_virtual_machine=True)))

    def test_nothing_where_amd_doesnt_say_it_nor_for_intel(self):
        # In the table without a date, out of the table, and Intel's, whose
        # dates come from another place.
        for dump in ("a8-6410", "athlon-3000g", "fx-8150", "athlon-ii-x2-250u",
                     "custom-apu-0405", "i5-10400"):
            with self.subTest(dump=dump):
                snapshot = shared_snapshot(EQUIPOS / dump)
                self.assertEqual([render.cpu_launch(t) for t in snapshot.cpu.types],
                                 [None] * len(snapshot.cpu.types))
                self.assertNotIn(_("cpu.field.launch"), screens.section(dump, "CPU"))


if __name__ == "__main__":
    unittest.main()
