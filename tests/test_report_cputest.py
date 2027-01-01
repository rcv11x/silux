"""The reports carry the latest comparable processor test, with every thread
and with one, in a section of their own beside the usual benchmark's."""

import dataclasses
import json
import pathlib
import re
import unittest

from silux import cputest, i18n, render, report
from silux.i18n import _
from tests.test_equipos import EQUIPOS, shared_snapshot
from tests.test_report_test_sections import SPANISH, section

# The reference machine's two last standard tests, as its history saved them.
REFERENCE_RUNS = pathlib.Path(__file__).resolve().parent / "fixtures" / "cputest" \
    / "5800x3d-reference.json"
TITLE = "Prueba de procesador"


def reference_runs() -> list:
    return [cputest._from_dict(row)
            for row in json.loads(REFERENCE_RUNS.read_text(encoding="utf-8"))]


def rows(text: str) -> dict[str, list[str]]:
    """The section's table, by row name."""
    found = {}
    for line in text.splitlines():
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        if line.startswith("| ") and len(cells) > 1:
            found[cells[0]] = cells[1:]
    return found


class Case(unittest.TestCase):
    def setUp(self):
        cputest.clear_history()
        self.addCleanup(cputest.clear_history)

    def report(self) -> str:
        return report.build(shared_snapshot(EQUIPOS / "5800x3d"))


class TestTheSection(Case):
    def test_the_reference_machine_with_every_thread_and_with_one(self):
        cputest.save_history(reference_runs())
        table = rows(section(self.report(), TITLE))
        self.assertEqual(table[""], ["Todos los hilos", "Un hilo"])
        # The reference is 1000 with every thread and with one.
        self.assertTrue(all(990 <= int(score) <= 1010 for score in table["Puntuación"]),
                        table["Puntuación"])
        self.assertEqual(table["Tabla"], ["efdf8818", "efdf8818"])
        self.assertEqual(table["Instrucciones"], ["avx2", "avx2"])
        self.assertEqual(table["Hilos"], ["16", "1"])
        self.assertEqual(table["Procesador"], ["AMD Ryzen 7 5800X3D 8-Core Processor"] * 2)
        self.assertEqual(table["Versión de Silux"], ["2026.11.28"] * 2)
        # What it ran in, measured clean.
        self.assertTrue(all(value.endswith(" GHz") for value in table["Reloj medio"]))
        self.assertEqual(table["Avisos (códigos)"], ["ninguno", "ninguno"])
        self.assertEqual(table["El reloj bajó"], ["no", "no"])
        self.assertEqual(table["Gobernador · driver · EPP"][0],
                         "powersave · amd-pstate-epp · balance_performance")

    def test_only_a_comparable_standard_test_goes(self):
        every, one = sorted(reference_runs(), key=lambda run: run.threads_asked)
        later = every.timestamp + 3600
        # Newer, but quick, and on battery: neither is set beside others.
        quick = dataclasses.replace(every, timestamp=later, seconds_asked=cputest.QUICK_S)
        battery = dataclasses.replace(every, timestamp=later + 1, on_battery=True)
        cputest.save_history([battery, quick, every, one])
        table = rows(section(self.report(), TITLE))
        self.assertEqual(table["Fecha"][0], render.moment(every.timestamp))
        cputest.save_history([battery, quick])
        self.assertNotIn(f"\n## {TITLE}\n", self.report())

    def test_a_clock_that_dropped_says_so(self):
        every = next(run for run in reference_runs() if run.threads_asked == cputest.ALL)
        for clocks, said in (
                ((4370.0,) * 12 + (4250.0,) * 18,
                 "desde el minuto 3, de 4370 a 4250 MHz, y se quedó abajo"),
                ((4370.0, 1000.0, 4370.0), "de 4370 a 1000 MHz en el minuto 1, y volvió a subir"),
                ((4370.0, 1000.0) * 3,
                 "al menos 3 veces, de 4370 a un mínimo de 1000 MHz; acabó a 1000 MHz"),
                ((4370.0, 1000.0, 3000.0),
                 "de 4370 a 1000 MHz en el minuto 1, y no se recuperó del todo: acabó a 3000 MHz")):
            with self.subTest(said):
                cputest.save_history([dataclasses.replace(every, clock_curve=clocks)])
                table = rows(section(self.report(), TITLE))
                self.assertEqual(table["El reloj bajó"], [said])
                self.assertEqual(table["Avisos (códigos)"], ["clock_dropped"])

    def test_one_that_sank_and_came_back_says_how_far(self):
        every = next(run for run in reference_runs() if run.threads_asked == cputest.ALL)
        for curve, said in (((1000.0, 240.0, 1000.0), "100 %, y llegó a bajar al 24 %"),
                            ((1000.0, 740.0, 740.0), "74 %"), ((1000.0, 1000.0), "100 %")):
            with self.subTest(said):
                cputest.save_history([dataclasses.replace(every, curve=curve)])
                self.assertEqual(rows(section(self.report(), TITLE))["Sostuvo"], [said])

    def test_nothing_that_identifies_the_person(self):
        cputest.save_history(reference_runs())
        text = section(self.report(), TITLE)
        self.assertIsNone(re.search(r"serial|/home/|@", text, re.I))


class TestTheFullReport(Case):
    def test_the_tab_says_its_choices_and_not_the_readings_of_the_moment(self):
        from tests import qt
        from silux.ui import full_report

        qt.app()
        cputest.save_history(reference_runs())
        text = full_report.build(shared_snapshot(EQUIPOS / "5800x3d"), sections=["Rendimiento"])
        self.assertIn("\nPrueba: Render · Núcleos: todos (16 hilos) · "
                      "Duración: Estándar (5 min)\n", text)
        # The CPU page reports each thread, and the section above the test.
        self.assertNotIn("Paquete", text)
        self.assertIsNone(re.search(r"^- CPU \d+:", text, re.M))
        self.assertIn("### Tus pruebas anteriores", text)

    def test_in_english_with_no_spanish(self):
        from tests import qt
        from silux.ui import full_report

        qt.app()
        cputest.save_history(reference_runs())
        previous = i18n.current()
        i18n.set_language("en")
        self.addCleanup(i18n.set_language, previous)
        text = full_report.build(shared_snapshot(EQUIPOS / "5800x3d"))
        processor = section(text, _("report.cputest.title"))
        self.assertIn("| | Every thread | One thread |", processor)
        self.assertEqual([line for line in processor.splitlines() if SPANISH.search(line)], [])
