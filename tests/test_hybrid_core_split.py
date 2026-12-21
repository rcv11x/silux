"""A hybrid processor's summary says how many cores of each type it has:
«14 núcleos · 14 hilos» on an Arrow Lake hid its 6 P and 8 E cores, with
no Hyper-Threading in either. Home and CPU say it the same way; a processor
with one core type keeps «8 núcleos»."""

import dataclasses
import unittest

from silux import render
from silux.i18n import _
from tests import pantalla, qt
from tests.test_equipos import EQUIPOS, shared_snapshot


class TestTheSplit(unittest.TestCase):
    def test_on_the_dumps(self):
        for dump, expected in (("core-ultra5-245k", "14 núcleos (6 P + 8 E)"),
                               ("i7-12700", "12 núcleos (8 P + 4 E)"),
                               ("5800x3d", "8 núcleos")):
            with self.subTest(dump=dump):
                self.assertEqual(render.cores_by_type(shared_snapshot(EQUIPOS / dump).cpu),
                                 expected)

    def test_each_maker_names_its_types(self):
        # AMD names neither P nor E, and an ARM's are big and LITTLE, as the
        # CPU page's sections name them.
        cpu = shared_snapshot(EQUIPOS / "i7-12700").cpu
        for vendor, architecture, expected in (
                ("AMD", "x86_64", "12 núcleos (8 de rendimiento + 4 de eficiencia)"),
                ("", "aarch64", "12 núcleos (8 grandes + 4 pequeños)")):
            types = tuple(dataclasses.replace(t, vendor=vendor, architecture=architecture)
                          for t in cpu.types)
            with self.subTest(vendor=vendor or architecture):
                self.assertEqual(render.cores_by_type(dataclasses.replace(cpu, types=types)),
                                 expected)

    def test_home_and_cpu_say_it(self):
        snapshot = shared_snapshot(EQUIPOS / "core-ultra5-245k")
        qt.app()
        with pantalla.Ventana(snapshot) as window:
            home = window.home_page.cpu
            said = render.cores_by_type(snapshot.cpu)
            self.assertTrue(home.detalle.text().startswith(f"{said} · {render.threads(14)}"),
                            home.detalle.text())
            window.select_section("CPU")
            # The split says it is hybrid: no «· híbrida» after it. One
            # socket isn't counted; its name is said.
            self.assertEqual(window.cpu_page.subtitle.text(),
                             "14 núcleos (6 P + 8 E) · 14 hilos · LGA 1851")

    def test_in_english(self):
        from silux import i18n

        previous = i18n.current()
        i18n.set_language("en")
        self.addCleanup(i18n.set_language, previous)
        cpu = shared_snapshot(EQUIPOS / "core-ultra5-245k").cpu
        self.assertEqual(render.cores_by_type(cpu), "14 cores (6 P + 8 E)")
        self.assertEqual(_("core.short.lpe"), "LP-E")


if __name__ == "__main__":
    unittest.main()
