"""When a processor came out: the month AMD's table gives for that exact
model, or the quarter Intel's ARK does, in the window, the terminal, the JSON
and the report; nothing where there is none, rather than its family's or a
sibling's."""

import importlib.util
import io
import json
import pathlib
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from unittest import mock

from silux import cli, db, i18n, render, report
from silux.i18n import _
from tests import screens
from tests.test_equipos import EQUIPOS, shared_snapshot

ROOT = pathlib.Path(__file__).resolve().parent.parent


def _tool(name: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / "tools" / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


generator = _tool("gen_cpu_db")
intel = _tool("gen_intel_specs")
# Four products of a comparison saved from ARK, cut from the page as it came.
COMPARISON = (ROOT / "tests" / "fixtures" / "intel-ark-launch-dates.html").read_text(encoding="utf-8")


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


class TestIntelsPages(unittest.TestCase):

    def test_a_saved_comparison(self):
        products, asked = intel.read_page(COMPARISON)
        self.assertEqual(asked, {"124969", "126687", "130408", "148964"})
        self.assertEqual(set(products), asked)
        self.assertEqual(products["126687"].launched, "2017-Q4")
        self.assertEqual(intel.rows(products)["CORE I5-8350U"], {
            "model": "CORE I5-8350U", "launched": "2017-Q3",
            "source": "https://www.intel.com/content/www/us/en/products/sku/124969/"
                      "intel-core-i58350u-processor-6m-cache-up-to-3-60-ghz/specifications.html"})

    def test_a_comparison_with_its_links_relative(self):
        """Saved in November 2026, ARK's comparison linked each product from
        its own site: the same products, with the source in full."""
        relative = COMPARISON.replace('href="https://www.intel.com/', 'href="/')
        self.assertNotIn('href="https://www.intel.com/content', relative)
        products, asked = intel.read_page(relative)
        self.assertEqual(set(products), asked)
        self.assertEqual(intel.rows(products), intel.rows(intel.read_page(COMPARISON)[0]))

    def test_a_name_sold_twice_with_two_dates_has_none(self):
        """The i5-8305G came with one Radeon and, two quarters later, with
        another: its brand string doesn't say which."""
        rows = intel.rows(intel.read_page(COMPARISON)[0])
        self.assertIsNone(rows["CORE I5-8305G"]["launched"])

    def test_the_shapes_of_a_date(self):
        for text, quarter in (("Q2'20", "2020-Q2"), ("Q4'99", "1999-Q4"), ("", None)):
            with self.subTest(text=text):
                self.assertEqual(intel.launch(text), quarter)
        for text in ("Q5'20", "Q2 2020", "Q1'20 Q2'20", "soon"):
            with self.subTest(text=text), self.assertRaises(ValueError):
                intel.launch(text)

    def test_a_product_on_no_page_is_said_and_nothing_written(self):
        """A comparison asks for every product ticked and shows two hundred."""
        with tempfile.TemporaryDirectory() as folder:
            table = pathlib.Path(folder) / "table.json"
            page = pathlib.Path(folder) / "page.html"
            page.write_text(COMPARISON.replace("productIds=", "productIds=199271,"),
                            encoding="utf-8")
            said = io.StringIO()
            with mock.patch.object(intel, "INTEL_SPECS", table), \
                    mock.patch("sys.argv", ["gen_intel_specs", "--write", folder]), \
                    redirect_stdout(io.StringIO()), redirect_stderr(said):
                self.assertEqual(intel.main(), 1)
            self.assertIn("199271", said.getvalue())
            self.assertFalse(table.exists())


class TestIntelsTable(unittest.TestCase):

    def test_ark_s_name_and_the_processor_s_are_one(self):
        for ark, brand in (
                ("Intel® Core™ i5-8350U Processor", "Intel(R) Core(TM) i5-8350U CPU @ 1.70GHz"),
                ("Intel® Core™ i3-1115G4 Processor",
                 "11th Gen Intel(R) Core(TM) i3-1115G4 @ 3.00GHz"),
                ("Intel® Core™ Ultra 5 Processor 225U", "Intel(R) Core(TM) Ultra 5 225U"),
                ("Intel® Celeron® Processor N4000", "Intel(R) Celeron(R) N4000 CPU @ 1.10GHz"),
                ("Intel® Xeon® Processor E3-1270 v2",
                 "Intel(R) Xeon(R) CPU E3-1270 V2 @ 3.50GHz")):
            with self.subTest(brand=brand):
                self.assertEqual(db.intel_model_key(ark), db.intel_model_key(brand))

    def test_the_exact_model_not_its_family(self):
        # Both Alder Lake: the K came out a quarter earlier.
        self.assertEqual(db.intel_launched("12th Gen Intel(R) Core(TM) i7-12700KF"), "2021-Q4")
        self.assertEqual(db.intel_launched("12th Gen Intel(R) Core(TM) i7-12700"), "2022-Q1")
        self.assertIsNone(db.intel_launched("Intel(R) Core(TM) i5-8305G CPU @ 2.80GHz"))
        # An engineering sample says no model, and an empty string is none.
        for brand in ("Genuine Intel(R) CPU 0000 @ 2.10GHz", "Intel(R) Core(TM) CPU", ""):
            self.assertIsNone(db.intel_launched(brand), brand)

    def test_every_row_is_one_the_generator_could_write(self):
        table = json.loads(db.INTEL_SPECS.read_text(encoding="utf-8"))
        self.assertEqual(table["format"], intel.FORMAT)
        models = [row["model"] for row in table["models"]]
        self.assertEqual(models, sorted(set(models)))
        for row in table["models"]:
            with self.subTest(model=row["model"]):
                self.assertEqual(row["model"], db.intel_model_key(row["model"]))
                self.assertRegex(row["source"],
                                 r"^https://www\.intel\.com/content/www/us/en/products/sku/\d+/")
                if row["launched"]:
                    self.assertRegex(row["launched"], r"^20[012]\d-Q[1-4]$")
                    self.assertLessEqual(row["launched"], "2026-Q4")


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
        self.assertEqual(render.cpu_launch(quarter), "3.er trimestre de 2016 · según AMD")
        with i18n.speaking("en"):
            self.assertEqual(render.cpu_launch(quarter), "Q3 2016 · per AMD")
        # A hypervisor passes the host's name on: not looked up.
        self.assertIsNone(render.cpu_launch(
            dataclasses.replace(quarter, in_virtual_machine=True)))

    def test_an_intel_by_its_quarter(self):
        for dump, quarter in (("i7-10700f", "2.º trimestre de 2020"),
                              ("core-ultra5-225u", "1.er trimestre de 2025"),
                              ("xeon-e3-1270v2", "2.º trimestre de 2012")):
            with self.subTest(dump=dump):
                said = f"{quarter} · según Intel"
                snapshot = shared_snapshot(EQUIPOS / dump)
                self.assertEqual({render.cpu_launch(t) for t in snapshot.cpu.types}, {said})
                self.assertIn(said, screens.section(dump, "CPU"))
                self.assertIn(f"- Lanzamiento: {said}", report._processor(snapshot))

    def test_nothing_where_the_maker_doesnt_say_it(self):
        # In AMD's table without a date, out of it, out of Intel's, and a
        # virtual machine with the name of a processor Intel's does have.
        for dump in ("a8-6410", "athlon-3000g", "fx-8150", "athlon-ii-x2-250u",
                     "custom-apu-0405", "core2-e7400", "qemu-kvm-virtio"):
            with self.subTest(dump=dump):
                snapshot = shared_snapshot(EQUIPOS / dump)
                self.assertEqual([render.cpu_launch(t) for t in snapshot.cpu.types],
                                 [None] * len(snapshot.cpu.types))
                self.assertNotIn(_("cpu.field.launch"), screens.section(dump, "CPU"))


if __name__ == "__main__":
    unittest.main()
