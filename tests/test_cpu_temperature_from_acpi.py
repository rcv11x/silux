"""A processor's temperature taken from an ACPI zone says so, and why.

A Ryzen AI 5 430 laptop (December 2026) has no k10temp: its kernel doesn't
know the processor's 00:18.3, 1022:114b, so the driver never binds. Its
«56 °C» on CPU and Home was the hottest of the firmware's three ACPI zones,
with nothing saying so. The figure now says where it comes from, and what
the running kernel says of the processor is told: from its own
modules.alias, never from a table copied into Silux, which the next kernel
would make wrong. Without that file, nothing is supposed. Texts approved by
the author.
"""

import json
import unittest
from typing import Optional

from silux import render
from silux.i18n import _
from tests import geometry, pantalla, qt
from tests.screens import section
from tests.test_equipos import EQUIPOS, shared_snapshot
from tests.test_volcar_equipo import _herramienta

DUMP = "ryzen-ai5-430"
WITH_K10TEMP = "ryzen5-4600h"
# k10temp's lines of a modules.alias, as a kernel writes them, and another
# module's beside them.
K10TEMP_ALIASES = ("alias pci:v00001022d0000124Bsv*sd*bc*sc*i* k10temp\n"
                   "alias pci:v00001022d00001463sv*sd*bc*sc*i* k10temp\n"
                   "alias pci:v00001022d0000114Bsv*sd*bc*sc*i* amd_atl\n")
KNOWING_IT = K10TEMP_ALIASES + "alias pci:v00001022d0000114Bsv*sd*bc*sc*i* k10temp\n"
# Another module's only: a kernel that doesn't bring k10temp at all.
WITHOUT_K10TEMP = "alias pci:v00001022d0000114Bsv*sd*bc*sc*i* amd_atl\n"
# A kernel with k10temp built in: its aliases in modules.builtin.modinfo,
# NUL-separated «module.key=value» entries, and none in modules.alias.
BUILTIN = ("k10temp.license=GPL\0"
           "k10temp.alias=pci:v00001022d0000124Bsv*sd*bc*sc*i*\0"
           "k10temp.alias=pci:v00001022d00001463sv*sd*bc*sc*i*\0"
           "amd_atl.alias=pci:v00001022d0000114Bsv*sd*bc*sc*i*\0")
BUILTIN_KNOWING_IT = BUILTIN + "k10temp.alias=pci:v00001022d0000114Bsv*sd*bc*sc*i*\0"
UNKNOWN = "prov.hwmon.k10temp.unknown"


def _snapshot(name: str, aliases: Optional[str], builtin: Optional[str] = None):
    """The dump's snapshot with its kernel's modules.alias holding `aliases`
    and its modules.builtin.modinfo holding `builtin`, as the machine has
    them; without the file when None, as the dump comes."""
    from silux.collector import Collector

    release = json.loads((EQUIPOS / name / "grabado.json").read_text())[
        "plataforma"]["uname"]["release"]
    with _herramienta().mounted(EQUIPOS / name) as root:
        folder = root / "lib/modules" / release
        for file, text in (("modules.alias", aliases), ("modules.builtin.modinfo", builtin)):
            if text is not None:
                folder.mkdir(parents=True, exist_ok=True)
                (folder / file).write_text(text)
        collector = Collector()
        try:
            return collector.snapshot()
        finally:
            collector.close()


def _unknown(snapshot) -> list:
    return [n for n in snapshot.notes if n.key == UNKNOWN]


class TestATemperatureFromAcpi(unittest.TestCase):

    def test_the_processor_knows_its_source(self):
        self.assertEqual(shared_snapshot(EQUIPOS / DUMP).cpu.temp_acpi_zones, 3)
        self.assertIsNone(shared_snapshot(EQUIPOS / "5800x3d").cpu.temp_acpi_zones)

    def test_its_figure_says_where_it_comes_from(self):
        source = _("cpu.tip.temp.acpi").format(n=3)
        self.assertEqual(render.cpu_temperature_source(shared_snapshot(EQUIPOS / DUMP).cpu),
                         source)
        app = qt.app()
        with pantalla.Ventana(shared_snapshot(EQUIPOS / DUMP)) as window:
            window.select_section("CPU")
            geometry.settle(app)
            self.assertIn(source, window.cpu_page.live.tile_temp._extra_tooltip)
        for dump in ("5800x3d", WITH_K10TEMP, "i5-4570"):
            with self.subTest(dump=dump):
                self.assertEqual(render.cpu_temperature_source(
                    shared_snapshot(EQUIPOS / dump).cpu), "")


class TestWhatTheRunningKernelSays(unittest.TestCase):

    def test_without_its_modules_alias_nothing_is_supposed(self):
        # The dump as it came: no modules.alias to read.
        self.assertFalse(_unknown(_snapshot(DUMP, None)))
        self.assertNotIn(_("prov.hwmon.k10temp.unknown.title"), section(DUMP, "CPU"))

    def test_a_kernel_without_its_alias_doesn_t_know_it(self):
        notes = _unknown(_snapshot(DUMP, K10TEMP_ALIASES))
        self.assertEqual(len(notes), 1)
        self.assertEqual(notes[0].title, _("prov.hwmon.k10temp.unknown.title"))
        self.assertEqual(notes[0].message, _(UNKNOWN).format(id="1022:114b"))

    def test_it_says_a_newer_kernel_could_add_it(self):
        # The author's text (13 December): «when it adds it» left unsaid
        # who would add what. It is a newer kernel, and then the
        # processor's own sensor shows.
        from silux import i18n

        self.addCleanup(i18n.set_language, i18n.current())
        for language, newer in (("es", "Si una versión nueva del kernel lo añade"),
                                ("en", "If a newer kernel adds it")):
            i18n.set_language(language)
            # Under «More information», after the notice's short line.
            self.assertIn(newer, _(f"{UNKNOWN}.why"))

    def test_a_kernel_with_its_alias_has_k10temp_to_load(self):
        snapshot = _snapshot(DUMP, KNOWING_IT)
        self.assertFalse(_unknown(snapshot))
        self.assertIn("k10temp", [hint.module for hint in snapshot.driver_hints])

    def test_a_kernel_without_k10temp_says_nothing(self):
        # Neither file has k10temp: that kernel doesn't bring it, and that
        # isn't the processor being unknown.
        snapshot = _snapshot(DUMP, WITHOUT_K10TEMP, "")
        self.assertFalse(_unknown(snapshot))
        self.assertNotIn("k10temp", [hint.module for hint in snapshot.driver_hints])

    def test_k10temp_built_in_is_looked_for_too(self):
        # Built in, its aliases are in modules.builtin.modinfo.
        notes = _unknown(_snapshot(DUMP, WITHOUT_K10TEMP, BUILTIN))
        self.assertEqual([n.message for n in notes], [_(UNKNOWN).format(id="1022:114b")])
        # Built in and knowing it: nothing to load, and nothing said.
        snapshot = _snapshot(DUMP, WITHOUT_K10TEMP, BUILTIN_KNOWING_IT)
        self.assertFalse(_unknown(snapshot))
        self.assertNotIn("k10temp", [hint.module for hint in snapshot.driver_hints])

    def test_where_k10temp_is_bound_nothing_is_said(self):
        snapshot = _snapshot(WITH_K10TEMP, K10TEMP_ALIASES)
        self.assertFalse(_unknown(snapshot))
        self.assertNotIn("k10temp", [hint.module for hint in snapshot.driver_hints])


if __name__ == "__main__":
    unittest.main()
