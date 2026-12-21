"""A card's own temperature heads «Consumo y temperaturas», named by where
its driver says it measures.

The big figure's temperature was the one sensor missing from the card's
list, under the hotspot and the memory chips. Now it is its first row,
with a decimal as the rest, and the terminal names it the same:
- «Temperatura (borde)»: amdgpu's «edge» label, or its firmware's edge
  reading (`gpu_metrics`);
- «Temperatura (paquete)»: xe's «pkg» label, and i915's only channel, which
  reads PCU_PACKAGE_TEMPERATURE (i915_hwmon.c, Linux 6.13);
- «Temperatura (chip)»: NVML's sensor «for the GPU die», «Chip» in Sensores
  too (the author's decision: «Núcleo» is the core clock on the same page);
- «Temperatura»: an unlabelled channel of any other driver (nouveau), which
  says nothing of where it measures.
An integrated card without a sensor of its own has no row: its tile shows
the processor package's, which isn't a sensor of the card (the author's
decision), and with nothing else the card hides whole, as before. Nor does
an APU whose driver reads the whole chip's register, the processor's too
(`temp_is_the_chips`: a Raven, a Mullins under radeon), whatever its label.

The cases, each from a dump but xe's, which no dump has: a dedicated AMD,
an AMD APU with a sensor of its own and two that read the chip's, an NVIDIA,
an Arc under i915, nouveau with and without hwmon, Intel's integrated
graphics, a card asleep, one with no driver, an emulated card, and a machine
with two cards (each its own).
"""

import re
import unittest

from silux import cli, i18n, render
from silux.i18n import _
from tests.screens import section
from tests.test_equipos import EQUIPOS, shared_snapshot

# Dump, driver of the card, the key of its row's name.
CASES = (
    ("5800x3d", "amdgpu", "gpu.sensor.temp.edge"),
    # An APU with a sensor of its own (Strix Point): its card, hidden before
    # for want of rows, now shows with this one.
    ("ryzen-ai9-hx370", "amdgpu", "gpu.sensor.temp.edge"),
    ("ryzen7-5800x-4070tis", "nvidia", "gpu.sensor.temp.die"),
    ("ryzen7-5800x-arc-a770", "i915", "gpu.sensor.temp.package"),
    # nouveau with hwmon: an unlabelled channel.
    ("core2-e7400", "nouveau", "gpu.sensor.temp"),
)
NAMES = ("gpu.sensor.temp", "gpu.sensor.temp.edge", "gpu.sensor.temp.package",
         "gpu.sensor.temp.die")


def _card(dump, driver):
    return next(g for g in shared_snapshot(EQUIPOS / dump).gpus if g.driver == driver)


def _temperature_rows(dump):
    """The main temperature's rows of every «Consumo y temperaturas» of the
    dump's Graphics page: not the tiles, also named «Temperatura»."""
    cards = section(dump, "Gráficos").split(f"#### {_('gpu.card.sensors')}")[1:]
    # Each card's rows, up to the next heading: under its title there may be
    # a line first, what the card doesn't have (its title's tooltip).
    return [line.split(":")[0] for card in cards for line in card.split("\n#", 1)[0].splitlines()
            if any(line.startswith(f"- {_(k)}:") for k in NAMES)]


def _sensor_rows(dump):
    """The rows of the first «Consumo y temperaturas» of the dump's
    Graphics page, as its reference has them."""
    text = section(dump, "Gráficos")
    start = text.index(f"#### {_('gpu.card.sensors')}") + 1
    # Up to the next heading: a line under the title may come first.
    block = text[start:].split("\n#", 1)[0]
    return [line for line in block.splitlines() if line.startswith("- ")]


class TestItsName(unittest.TestCase):

    def test_by_what_the_driver_says(self):
        for dump, driver, key in CASES:
            with self.subTest(dump=dump):
                name, celsius = render.gpu_temperature(_card(dump, driver))
                self.assertEqual(name, _(key))
                self.assertIsNotNone(celsius)


class TestFromTheFirmware(unittest.TestCase):
    """Where hwmon gave none, amdgpu's telemetry (`gpu_metrics`): its 1.x
    tables, a dedicated card's, give the edge; the APUs' (2.1, 3.0) give
    `temperature_gfx` in that place, which says nothing of where."""

    def test_only_a_dedicated_cards_table_says_edge(self):
        from silux.gpumetrics import Metrics
        from silux.providers.drm import _fill_gaps

        for version, sensor in (("1.3", "edge"), ("2.1", None), ("3.0", None)):
            with self.subTest(version=version):
                gpu = {"temp_c": None, "temp_sensor": None}
                _fill_gaps(gpu, Metrics(version=version, temp_edge_c=48.0))
                self.assertEqual((gpu["temp_c"], gpu["temp_sensor"]), (48.0, sensor))


class TestOnThePage(unittest.TestCase):

    def test_first_with_a_decimal(self):
        for dump, driver, _key in CASES:
            with self.subTest(dump=dump):
                name, celsius = render.gpu_temperature(_card(dump, driver))
                self.assertEqual(_sensor_rows(dump)[0], f"- {name}: {render.temperature(celsius)}")

    def test_without_its_own_temperature_there_is_no_row(self):
        # The integrated card's tile keeps the package's, named so.
        gpu = _card("i5-10400", "i915")
        self.assertIsNone(gpu.temp_c)
        self.assertIsNotNone(gpu.package_temp_c)
        names = [_(k) for k in NAMES]
        for dump in ("i5-10400", "ryzen7-5800x-nouveau", "qemu-kvm"):
            with self.subTest(dump=dump):
                text = section(dump, "Gráficos")
                self.assertFalse([n for n in names if f"- {n}:" in text])
        self.assertIn(f"- {_('gpu.tile.temp.package')}: {render.temperature(gpu.package_temp_c)}",
                      section("i5-10400", "Gráficos"))

    def test_each_card_its_own(self):
        # An Intel's integrated graphics and an NVIDIA in one machine: the
        # NVIDIA's row, and none for the integrated one.
        self.assertEqual(_temperature_rows("core-ultra9-285k"),
                         [f"- {_('gpu.sensor.temp.die')}"])

    def test_sensores_names_an_arcs_package_so(self):
        # i915's one channel, unlabelled, and xe's «pkg» and «vram» labels.
        from silux.providers import hwmon

        snapshot = shared_snapshot(EQUIPOS / "ryzen7-5800x-arc-a770")
        names = {s.label for s in snapshot.sensors if s.key == "i915/temp1"}
        self.assertEqual(names, {_("sensor.package")})
        self.assertEqual(hwmon._friendly("xe", "temp", "2", "pkg"), _("sensor.package"))
        self.assertEqual(hwmon._friendly("xe", "temp", "3", "vram"), _("gpu.sensor.memtemp"))

    def test_asleep_or_without_a_driver_no_row(self):
        # A nouveau card asleep (i7-4710hq) and one with no driver bound
        # (i5-12450h-no-driver): nothing read, so no temperature and no row;
        # beside them, Intel's integrated graphics, without one of its own.
        for dump in ("i7-4710hq", "i5-12450h-no-driver"):
            with self.subTest(dump=dump):
                snapshot = shared_snapshot(EQUIPOS / dump)
                self.assertTrue(all(g.temp_c is None for g in snapshot.gpus))
                self.assertEqual(_temperature_rows(dump), [])

    def test_an_apu_reading_the_chip_has_no_row(self):
        # A Raven under amdgpu (labelled «edge») and a Mullins under radeon:
        # the driver reads the whole chip's register, the processor's too.
        # Their tile says «la de la CPU»; no row says it's the card's own, nor
        # «borde», and their card stays hidden as before. What they measure is
        # the package (the JSON's `temp_sensor`, the terminal's name), not the
        # «edge» amdgpu labels a Raven's with (the author's decision).
        for dump, driver in (("athlon-3000g", "amdgpu"), ("a8-6410", "radeon")):
            with self.subTest(dump=dump):
                gpu = _card(dump, driver)
                self.assertTrue(gpu.temp_is_the_chips)
                self.assertEqual(gpu.temp_sensor, "package")
                self.assertEqual(render.gpu_temperature(gpu)[0], _("gpu.sensor.temp.package"))
                self.assertEqual(_temperature_rows(dump), [])

    def test_in_sensors_an_apu_reading_the_chip_has_the_package(self):
        # Sensores named the same channel «Borde» (amdgpu's «edge») and
        # «Temperatura 1» (radeon's unlabelled temp1). Only the name changes:
        # the key is the one already kept (`sensor_keys.json`), for the
        # minimums and for whoever reads it with `--get`.
        import json
        kept = json.loads((EQUIPOS.parent / "sensor_keys.json").read_text(encoding="utf-8"))
        for dump, driver, key in (("athlon-3000g", "amdgpu", "amdgpu/temp1"),
                                  ("a8-6410", "radeon", "radeon/temp1")):
            with self.subTest(dump=dump):
                snapshot = shared_snapshot(EQUIPOS / dump)
                gpu = next(g for g in snapshot.gpus if g.driver == driver)
                sensor = next(s for s in snapshot.sensors if s.key == key)
                self.assertEqual(sensor.device_key, f"gpu:{gpu.pci_slot}")
                self.assertEqual(sensor.label, _("sensor.package"))
                self.assertIn(key, kept[dump]["sensors"])
                self.assertFalse(sensor.unnamed)
        # A dedicated card's «edge» is the edge, and stays so.
        sensor = next(s for s in shared_snapshot(EQUIPOS / "5800x3d").sensors
                      if s.chip == "amdgpu" and s.chip_label == "edge")
        self.assertEqual(sensor.label, _("sensor.edge"))

    def test_beside_a_dedicated_card_only_the_apus_is_renamed(self):
        # No dump has an APU reading the chip and a dedicated card, the
        # common mixture (an Athlon 3000G with an RX): the two real cards in
        # one draft, both «edge», as amdgpu keys them then («amdgpu-<slot>»).
        # The APU's is renamed by its channel, labelled or not (an older
        # amdgpu leaves temp1 unlabelled); the dedicated card's stays; keys
        # don't move.
        import dataclasses

        from silux.model import Sensor, SensorKind
        from silux.providers.base import Draft
        from silux.providers.derived import DerivedSensors

        def raw(gpu):
            return {f.name: getattr(gpu, f.name) for f in dataclasses.fields(gpu)}

        apu = _card("athlon-3000g", "amdgpu")
        dedicated = _card("5800x3d", "amdgpu")
        for apu_label in ("edge", None):
            with self.subTest(apu_label=apu_label):
                sensors = [
                    Sensor(key=f"amdgpu-{gpu.pci_slot}/temp1", chip="amdgpu", device=gpu.name,
                           label=_("sensor.edge"), kind=SensorKind.TEMPERATURE, value=40.0,
                           device_key=f"gpu:{gpu.pci_slot}", chip_label=label)
                    for gpu, label in ((apu, apu_label), (dedicated, "edge"))]
                draft = Draft()
                draft.gpus = [raw(apu), raw(dedicated)]
                draft.sensors = list(sensors)
                DerivedSensors._chip_temperature_as_package(draft)
                self.assertEqual([s.label for s in draft.sensors],
                                 [_("sensor.package"), _("sensor.edge")])
                self.assertEqual([s.key for s in draft.sensors], [s.key for s in sensors])

    def test_its_tooltip_says_its_the_whole_chips(self):
        from tests import pantalla, qt

        qt.app()
        snapshot = shared_snapshot(EQUIPOS / "athlon-3000g")
        sensor = next(s for s in snapshot.sensors if s.key == "amdgpu/temp1")
        with pantalla.Ventana(snapshot) as window:
            window.select_section("Sensores")
            qt.app().processEvents()
            page = window.monitor_page
            self.assertIn(_("sensors.chip.apu"), page._tooltip(sensor, ()))

    def test_an_apu_under_radeon_names_what_its_driver_doesnt_give(self):
        # Its foot isn't amdgpu's («the power is the whole processor's, the
        # second temperature the SoC's»): radeon gives one temperature and a
        # clock. Hidden with its card today; the rule, read directly.
        # The chipset's graphics under radeon (an RS880) the same, and none of
        # an APU's: it isn't in the processor.
        from silux.ui.pages.graphics import not_applicable

        for dump, apu in (("a8-6410", True), ("athlon-ii-x2-250u", False)):
            with self.subTest(dump=dump):
                hidden, feet = not_applicable(_card(dump, "radeon"))
                self.assertIn(_("gpu.na.radeon.integrated"), feet["sensors"])
                self.assertNotIn(_("gpu.na.apu"), feet["sensors"])
                self.assertIn("gpu.tile.power", hidden["sensors"])
                self.assertEqual(_("gpu.na.apu.link") in feet["clocks"], apu)

    def test_sensores_names_the_nvidia_die_so(self):
        snapshot = shared_snapshot(EQUIPOS / "ryzen7-5800x-4070tis")
        names = {s.label for s in snapshot.sensors
                 if s.chip == "drm" and s.key.endswith("/temp")}
        self.assertEqual(names, {_("sensor.gpu.die")})


class TestInTheTerminal(unittest.TestCase):

    def test_named_as_on_the_page(self):
        previous = i18n.current()
        self.addCleanup(i18n.set_language, previous)
        i18n.set_language(i18n.TERMINAL)
        for dump, driver, _key in CASES:
            with self.subTest(dump=dump):
                snapshot = shared_snapshot(EQUIPOS / dump)
                name, celsius = render.gpu_temperature(_card(dump, driver))
                self.assertRegex(cli.dump(snapshot, cli.Style(enabled=False)),
                                 rf"\n  {re.escape(name)}\s+{re.escape(render.temperature(celsius))}\n")


if __name__ == "__main__":
    unittest.main()
