"""Las zonas térmicas de ACPI que no miden nada, y las temperaturas sin nombre.

En muchas placas de sobremesa el firmware declara zonas térmicas que no están
conectadas a ningún sensor y devuelve siempre el mismo número: 16.8 °C las
tres del X570 AORUS ELITE, 27.8 °C la del H510M. Salían en el árbol como una
temperatura más de la placa, y 16.8 °C dentro de una caja no lo ha medido
nadie. No se esconden —el equipo las publica— pero se dice que no son una
medida, y no cuentan como temperatura de nada.

Y las temperaturas de la placa que el driver numera sin decir dónde están
(`it87`, `gigabyte_wmi`) tenían el mismo problema que las tensiones y ningún
pie que lo dijera.
"""

import dataclasses
import os
import pathlib
import shutil
import tempfile
import unittest
from unittest import mock

from silux.model import SensorKind
from silux.providers.base import Draft
from silux.providers.hwmon import GPU_CHIP, SUPERIO_CHIPS, HwmonSensors
from tests import qt
from tests.test_equipos import EQUIPOS, foto, volcados
from tests.test_volcar_equipo import _herramienta

try:
    from PySide6.QtWidgets import QApplication
except ImportError:                                    # pragma: no cover
    QApplication = None


def _acpitz(f):
    return [s for s in f.sensors if s.chip == "acpitz"]


# Whether each dump's firmware fills its ACPI zone with a fixed number. Not
# every acpitz is filler: a ThinkPad T14 measures with it (33 °C, with the
# CPU), and «every acpitz is filler» came from desktop boards. A new dump with
# a zone has to say which it is.
FILLER = {"5800x3d": True, "5800x3d-noviembre": True, "i5-10400": True, "i5-10400-turbo": True, "i5-10400-rapl": True,
          # 27.8 °C under load, the package at 55: the H510M's fixed number.
          "i5-10400-turbo-diciembre": True,
          "i5-1135g7": False, "i5-12450h": True, "i5-12450h-no-driver": True,
          # 44 °C with the package at 44, and moving with it (44 to 46).
          "i5-1135g7-zfs": False,
          "i7-10700f": True,
          # 16.8 °C on both zones, flat, as on our desktops; the same board
          # after a BIOS update.
          "ryzen3-4100": True, "ryzen3-4100-acpi-cpufreq": True,
          # 27.8 and 29.8 °C, the Intel firmware's usual pair.
          "i5-3330": True,
          # Each follows its processor: 35.5 °C with the cores at 35, and
          # 74 °C with thinkpad_acpi's CPU at 74.
          "core2-p8400": False, "core2-p8400-antix": False, "i5-8350u": False,
          # 67.5 °C with the core at 67, and 55 °C with ASUS's sensor at 55.
          "celeron-560": False, "i7-4710hq": False,
          # 27.8 and 29.8 °C again, with the package at 39 (and at 31).
          "celeron-g3900": True, "celeron-g3900-kernel7": True,
          # 27.8 and 10.0 °C, with the package at 49.
          "i3-1115g4": True,
          # 16.8 and 27.8 °C, with the package at 85.
          "i7-12700kf": True,
          # 27.8 and 29.8 °C, with the package at 23.
          "i7-6700k": True,
          # 39 °C on both zones, with Tctl at 38.5.
          "ryzen-ai9-hx370": False,
          # 27.8 and 29.8 °C, with the package at 51 and the cores at 48–52.
          "xeon-e3-1270v2": True,
          # 16.8 °C, with Tctl at 74.
          "7800x3d": True,
          # 81.5 °C with the package at 81.
          "i7-3517u": False,
          # 27.8 and 29.8 °C, the same pair as above, with the package at 31.
          "i5-4590": True,
          # 16.8 and 27.8 °C, with the package at 38.
          "core-ultra5-245k": True,
          # 16.8 °C on both zones, with Tctl at 25.
          "ryzen5-5500": True,
          # 27.8 and 29.8 °C, the Intel pair, with the package at 37.
          "i5-8600k": True,
          # 39 °C with the package at 36; in its report it went from 35 to
          # 41 °C along with it.
          "m3-8100y": False,
          # 60 °C with Tctl at 60, and from 51 to 74 °C with it in its report.
          "custom-apu-0405": False,
          # 61 °C with Tctl at 61.2, and from 59 to 63 °C with it (59.8 to
          # 63.1) in its report.
          "custom-apu-0405-steamos": False,
          # 63 °C with Tctl at 61.4, and from 51 to 64 °C with it (51.4 to
          # 65.9) in its report.
          "custom-apu-0405-steamos-wifi": False,
          # 56 °C with the package at 56, and from 47 to 61 °C with it (47 to
          # 59) in its report.
          "i5-2450m": False,
          # One of each: 48 °C with the package at 49, and from 48 to 72 °C
          # with it (49 to 75) in its report; and 29.8 °C, never moving.
          "i3-2350m": {"Temperatura 1": False, "Temperatura 2": True},
          # 27.8 °C, the Intel filler, with the package at 47.
          "n100": True,
          # 16.8 °C, never moving, with Tctl at 36.6, as on the other AM4s.
          "ryzen7-5700x3d": True,
          # One of each, zone by zone: 50 °C with the package at 50, and
          # 27.8 °C, the Intel filler.
          "i9-12900k": {"Temperatura 1": False, "Temperatura 2": True},
          # 16.8 °C on both zones, with Tctl at 30, as on its other dump.
          "ryzen5-5500-nvml": True,
          # 48 °C with the package at 52; from 47 to 52 °C in its report.
          "core-ultra5-225u": False,
          # 16.8 °C on its three zones, with Tctl at 61.
          "ryzen9-3900x": True,
          # 27.8 °C, the Intel filler, with the package at 60.
          "i7-9700t": True,
          # Not marked, and doubtful: 20.0 °C through its whole report (Tctl
          # from 33 to 46), and 32.0 °C through the LG gram's (the package at
          # 50). Neither value is a known filler nor has a low critical: what
          # they are waits for their testers (propuestas, 9 December).
          "ryzen7-8745hs": False,
          "i5-1340p": False,
          # Measures: 42 to 43 °C over its report's seven samples.
          "ryzen3-3100": False,
          # The same board: 42 to 55 °C over its report's samples.
          "ryzen3-3100-idle": False,
          # Measures: 35 to 55 °C over its report's 80 samples.
          "ryzen5-4600h": False,
          # 42, 56 and 20 °C in a report of one sample (from the terminal):
          # none is one of the firmware's known fixed values, and the one at
          # 56 has a passive trip point, as a zone that follows the CPU.
          "ryzen-ai5-430": False,
          # 16.8 and 27.8 °C, flat, as on the other desktops.
          "i5-10400-b560m": True,
          # 27.8 and 29.8 °C, the Intel firmware's usual pair.
          "i5-4570": True,
          # The same pair again, with the package at 42.
          "i7-4790-void": True,
          # 16.8 °C, the desktops' fixed value, with Tctl at 71.5.
          "ryzen7-8700g": True,
          # Measures: 47 to 52 °C over its report's 83 samples, with the
          # cores at the same.
          "core2-t5550": False,
          # Measures: its four zones went from 33.8 to 74.8 °C over its
          # report's 895 samples, with the embedded controller's probes.
          "ryzen-ai-max-395": False,
          # 16.8 °C, the desktops' fixed value, with Tctl at 42.5.
          "ryzen5-5600g-rx5500xt": True,
          # 55 °C with Tctl at 55, and from 51 to 67 °C with it (51.9 to
          # 67.9) in its report.
          "ryzen5-2500u": False}


class TestLasZonasQueNoMiden(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.fotos = {c.name: foto(c)[0] for c in volcados()}

    def test_los_volcados_tienen_el_caso(self):
        self.assertEqual({s.value for s in _acpitz(self.fotos["5800x3d"])}, {16.8})
        self.assertEqual({s.value for s in _acpitz(self.fotos["i5-10400"])}, {27.8})

    def test_se_marcan_y_solo_ellas(self):
        # A virtual machine has no thermal zone.
        for nombre, f in self.fotos.items():
            with self.subTest(equipo=nombre):
                zonas = _acpitz(f)
                if zonas:
                    self.assertIn(nombre, FILLER, "a new dump with acpitz: say if it measures")
                    expected = FILLER[nombre]
                    if isinstance(expected, dict):
                        self.assertEqual({s.label: s.placeholder for s in zonas}, expected)
                    else:
                        self.assertEqual({s.placeholder for s in zonas}, {expected})
                # Besides the zones, only what a Super I/O, a card or a
                # ThinkPad's embedded controller gives for an input with
                # nothing on it: zero or below.
                self.assertFalse([s.key for s in f.sensors
                                  if s.placeholder and s.chip not in ("acpitz", "thinkpad")
                                  and not (SUPERIO_CHIPS.match(s.chip) or GPU_CHIP.match(s.chip))])
                self.assertFalse([s.key for s in f.sensors
                                  if s.placeholder and s.chip != "acpitz" and s.value > 0])

    def test_a_thinkpads_probes_at_zero_are_fixed_values(self):
        """thinkpad_acpi publishes every slot of the embedded controller's
        table, and the ones with no probe behind read 0 °C the whole
        session: five in an X1 Yoga, six in a T480s. They aren't hidden:
        they go with the firmware's fixed values. The ones that measure
        stay as they are."""
        seen = 0
        for name in ("i5-1135g7", "i5-1135g7-zfs", "i5-8350u", "core-ultra5-225u"):
            with self.subTest(equipo=name):
                probes = [s for s in self.fotos[name].sensors if s.chip == "thinkpad"
                          and s.kind is SensorKind.TEMPERATURE]
                self.assertTrue(probes)
                for sensor in probes:
                    self.assertEqual(sensor.placeholder, sensor.value <= 0, sensor.label)
                    seen += sensor.placeholder
        self.assertEqual(seen, 14)

    def test_a_thinkpads_fixed_probes_are_folded_apart_in_sensors(self):
        from silux.i18n import _
        from tests import pantalla
        from tests.test_equipos import shared_snapshot

        qt.app()
        with pantalla.Ventana(shared_snapshot(EQUIPOS / "i5-1135g7-zfs")) as window:
            window.select_section("Sensores")
            tree = window.monitor_page.tree
            titles, pending = [], [tree.topLevelItem(i) for i in range(tree.topLevelItemCount())]
            while pending:
                item = pending.pop()
                titles.append(item.text(0))
                pending.extend(item.child(j) for j in range(item.childCount()))
        self.assertIn(_("sensors.temps.fixed").format(n=5), titles)

    def test_el_informe_lo_dice_al_lado_del_numero(self):
        from silux import report

        texto = report.build(self.fotos["5800x3d"])
        self.assertEqual(texto.count("16.8 °C (relleno del firmware"), 3, texto[-3000:])
        self.assertNotIn("47.6 °C (relleno", texto)

    def test_no_se_avisa_de_ellas(self):
        # A zone that measures keeps its limits; a filler one has none.
        for f in self.fotos.values():
            for sensor in (s for s in _acpitz(f) if s.placeholder):
                self.assertEqual(sensor.alarm_level, "ok")
                self.assertIsNone(sensor.critical)


class TestUnaZonaQueSiMide(unittest.TestCase):
    """En un portátil la zona de ACPI es un sensor de verdad, y puede pasar
    por 27.8 °C como por cualquier otro valor."""

    def _leer(self, proveedor, raiz, miligrados, critica=None):
        zona = raiz / "sys/class/hwmon/hwmon0"
        zona.mkdir(parents=True, exist_ok=True)
        (zona / "name").write_text("acpitz\n")
        (zona / "temp1_input").write_text(f"{miligrados}\n")
        if critica is not None:
            (zona / "temp1_crit").write_text(f"{critica}\n")
        draft = Draft()
        with mock.patch.dict(os.environ, {"SILUX_SYSROOT": str(raiz)}):
            from silux import sysroot
            sysroot.forget()
            self.addCleanup(sysroot.forget)
            proveedor.collect(draft)
        return next(s for s in draft.sensors if s.chip == "acpitz")

    def test_each_fillers_number(self):
        for millidegrees in (10000, 16800, 27800, 29800):
            with self.subTest(millidegrees=millidegrees), tempfile.TemporaryDirectory() as tmp:
                self.assertTrue(self._leer(HwmonSensors(), pathlib.Path(tmp),
                                           millidegrees).placeholder)

    def test_la_que_se_ha_visto_moverse_ya_no_se_marca(self):
        with tempfile.TemporaryDirectory() as tmp:
            raiz = pathlib.Path(tmp)
            proveedor = HwmonSensors()
            self.assertFalse(self._leer(proveedor, raiz, 45000).placeholder)
            # Pasa por el valor de relleno después de haber marcado otro.
            self.assertFalse(self._leer(proveedor, raiz, 27800).placeholder)

    def test_la_de_relleno_pierde_sus_limites(self):
        # ACPI zones usually declare a critical trip point, filler or not.
        with tempfile.TemporaryDirectory() as tmp:
            raiz = pathlib.Path(tmp)
            relleno = self._leer(HwmonSensors(), raiz, 16800, critica=105000)
            self.assertTrue(relleno.placeholder)
            self.assertIsNone(relleno.critical)
            self.assertEqual(relleno.alarm_level, "ok")
            self.assertEqual(self._leer(HwmonSensors(), raiz, 35500, critica=105000).critical,
                             105.0)

    def test_y_la_que_arranca_en_el_valor_deja_de_marcarse_al_moverse(self):
        with tempfile.TemporaryDirectory() as tmp:
            raiz = pathlib.Path(tmp)
            proveedor = HwmonSensors()
            self.assertTrue(self._leer(proveedor, raiz, 27800).placeholder)
            self.assertFalse(self._leer(proveedor, raiz, 31000).placeholder)
            self.assertFalse(self._leer(proveedor, raiz, 27800).placeholder)


# From two reports: an i7-12700's nct6798 (an ASRock H670), with inputs the
# board never wired and PCH readings the firmware never passes on, and an
# RX 5500 XT, whose driver gives 0 for the memory sensor it lacks. Millidegrees.
NCT6798 = {"SYSTIN": 21000, "CPUTIN": 0, "AUXTIN0": 16000, "AUXTIN1": 23000,
           "AUXTIN2": 35000, "AUXTIN3": -1000, "PECI Agent 0": 26000,
           "AUXTIN4": 32000, "PCH_CHIP_CPU_MAX_TEMP": 0, "PCH_CHIP_TEMP": 0,
           "PCH_CPU_TEMP": 0, "PCH_MCH_TEMP": 0}
RX_5500_XT = {"edge": 42000, "junction": 43000, "mem": 0}
NOT_MEASURED = {"CPUTIN", "AUXTIN3", "PCH_CHIP_CPU_MAX_TEMP", "PCH_CHIP_TEMP",
                "PCH_CPU_TEMP", "PCH_MCH_TEMP", "mem"}
# Their fans, from the same reports, in RPM: a stopped one is a reading.
FANS = {"nct6798": {"fan1_input": 1094, "fan3_input": 0}, "amdgpu": {"fan1_input": 0}}


class TestInputsThatMeasureNothing(unittest.TestCase):

    def _collect(self, provider=None, nct=NCT6798):
        root = pathlib.Path(self._tmp.name)
        for number, (chip, channels) in enumerate((("nct6798", nct),
                                                   ("amdgpu", RX_5500_XT))):
            folder = root / f"sys/class/hwmon/hwmon{number}"
            folder.mkdir(parents=True, exist_ok=True)
            (folder / "name").write_text(f"{chip}\n")
            for index, (label, millidegrees) in enumerate(channels.items(), 1):
                (folder / f"temp{index}_label").write_text(f"{label}\n")
                (folder / f"temp{index}_input").write_text(f"{millidegrees}\n")
                (folder / f"temp{index}_crit").write_text("115000\n")
            for file_name, rpm in FANS[chip].items():
                (folder / file_name).write_text(f"{rpm}\n")
        draft = Draft()
        with mock.patch.dict(os.environ, {"SILUX_SYSROOT": str(root)}):
            from silux import sysroot
            sysroot.forget()
            self.addCleanup(sysroot.forget)
            (provider or HwmonSensors()).collect(draft)
        return draft

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)

    def test_they_are_marked_and_only_they(self):
        sensors = self._collect().sensors
        marked = {s.chip_label for s in sensors if s.placeholder}
        self.assertEqual(marked, NOT_MEASURED)
        for sensor in (s for s in sensors if s.placeholder):
            self.assertIsNone(sensor.critical)
            self.assertEqual(sensor.alarm_level, "ok")

    def test_a_stopped_fan_is_a_reading(self):
        fans = {(s.chip, s.key.rsplit("/", 1)[1]): s for s in self._collect().sensors
                if s.kind is SensorKind.FAN}
        self.assertEqual({key: s.value for key, s in fans.items()},
                         {("nct6798", "fan1"): 1094, ("nct6798", "fan3"): 0,
                          ("amdgpu", "fan1"): 0})
        self.assertFalse([key for key, s in fans.items() if s.placeholder])

    def test_one_seen_measuring_is_not_marked_again(self):
        provider = HwmonSensors()
        self._collect(provider, nct={**NCT6798, "AUXTIN3": 24000})
        sensors = self._collect(provider).sensors
        self.assertFalse(next(s for s in sensors if s.chip_label == "AUXTIN3").placeholder)

    @unittest.skipIf(QApplication is None, "sin PySide6")
    def test_the_foot_says_what_they_are(self):
        from silux import render
        from silux.i18n import _
        from silux.settings import Preferences
        from silux.tracking import Tracker
        from silux.ui import theme
        from silux.ui.pages.monitor import MonitorPage

        app = qt.app()
        page = MonitorPage(theme.palette_for(app, "dark"), Preferences().normalized(),
                           Tracker())
        self.addCleanup(page.deleteLater)
        page.apply(self._collect().freeze())
        foot = page.absent.text().split("\n")
        zero, below = render.temperature(0.0), render.temperature(-1.0)
        # «nct6798: un 0.0 °C o -1.0 °C fijo no es una medida…»
        self.assertIn(_("sensors.placeholder.input").format(
            chip="nct6798", valor=f"{zero} {_('list.or')} {below}"), foot)
        self.assertIn(_("sensors.placeholder.input").format(chip="amdgpu", valor=zero), foot)
        # Not the ACPI zones' sentence: there is no thermal zone here.
        self.assertFalse([line for line in foot if line.startswith("nct6798")
                          and line.endswith(_("sensors.placeholder")[-30:])])


@unittest.skipIf(QApplication is None, "sin PySide6")
class TestEnLaPaginaDeSensores(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.fotos = {n: foto(EQUIPOS / n)[0] for n in ("5800x3d", "i5-10400")}

    def _pagina(self, f):
        from silux.settings import Preferences
        from silux.tracking import Tracker
        from silux.ui import theme
        from silux.ui.pages.monitor import MonitorPage

        app = qt.app()
        pagina = MonitorPage(theme.palette_for(app, "dark"), Preferences().normalized(),
                             Tracker())
        self.addCleanup(pagina.deleteLater)
        pagina.apply(f)
        return pagina

    def test_el_pie_dice_que_no_son_una_medida(self):
        for nombre, valor in (("5800x3d", "16.8"), ("i5-10400", "27.8")):
            with self.subTest(equipo=nombre):
                pie = self._pagina(self.fotos[nombre]).absent.text()
                # The ACPI table's zone, in plain words (`render.chip_name`).
                self.assertIn("ACPI", pie)
                self.assertNotIn("acpitz", pie)
                self.assertIn(valor, pie)

    def test_la_fila_lo_dice_al_pasar_el_raton_y_va_apagada(self):
        pagina = self._pagina(self.fotos["5800x3d"])
        arbol = pagina.tree
        fila = arbol._rows["acpitz/temp1"]
        buena = arbol._rows["k10temp/temp1"]
        self.assertIn("16.8", fila.toolTip(1))
        self.assertIn("firmware", fila.toolTip(1))
        self.assertNotIn("firmware", buena.toolTip(1))
        self.assertEqual(fila.foreground(1).color(), arbol._p.q("muted"))
        self.assertNotEqual(buena.foreground(1).color(), arbol._p.q("muted"))

    def test_el_pie_nombra_los_chips_con_temperaturas_sin_nombre(self):
        pie = self._pagina(self.fotos["5800x3d"]).absent.text()
        frase = next(f for f in pie.split("\n") if "temperatura" in f.lower()
                     and "Gigabyte" in f)
        self.assertIn("it8688", frase)
        # El de relleno tiene su propia frase, y una tarjeta de red con una
        # sola temperatura no tiene nada que distinguir.
        self.assertNotIn("ACPI", frase)
        self.assertNotIn("r8169", frase)

    def test_en_el_intel_no_hay_nada_que_decir_de_temperaturas_sin_nombre(self):
        pie = self._pagina(self.fotos["i5-10400"]).absent.text()
        self.assertNotIn("drivetemp", pie)
        self.assertNotIn("coretemp", pie)

    def test_cada_cosa_en_su_renglon(self):
        # Tres explicaciones seguidas en un párrafo no las lee nadie.
        pie = self._pagina(self.fotos["5800x3d"]).absent.text()
        self.assertGreaterEqual(len(pie.split("\n")), 3, pie)


class TestInTheReport(unittest.TestCase):
    """Greyed in the window; the report has no colour, so its tree says it."""

    def test_the_fixed_reading_says_what_it_is(self):
        from silux.i18n import _
        from silux.ui import full_report

        qt.app()
        mark = f"({_('report.placeholder')})"
        for dump, fixed in (("i5-12450h", "27.8 °C"), ("5800x3d", "16.8 °C")):
            with self.subTest(dump=dump):
                text = full_report.build(foto(EQUIPOS / dump)[0], sections=["Sensores"])
                marked = [line for line in text.splitlines() if mark in line]
                self.assertTrue(marked)
                self.assertTrue(all(f"{fixed} {mark}" in line for line in marked), marked)


class TestNoCuentaComoTemperaturaDeNada(unittest.TestCase):

    def test_un_procesador_sin_sensor_propio_no_toma_la_de_relleno(self):
        # Sin coretemp ni k10temp, la temperatura del procesador caía a la
        # zona de ACPI: 27.8 °C clavados, con pinta de dato bueno.
        volcar = _herramienta()
        with volcar.mounted(EQUIPOS / "i5-10400") as raiz:
            # Como en un kernel sin el módulo `coretemp` cargado.
            for enlace in list((raiz / "sys/class/hwmon").iterdir()):
                if (enlace / "name").read_text().strip() == "coretemp":
                    shutil.rmtree(enlace.resolve())
                    enlace.unlink()
            from silux.collector import Collector
            recolector = Collector()
            try:
                recolector.snapshot()
                f = recolector.snapshot()
            finally:
                recolector.close()
        self.assertTrue(_acpitz(f))
        self.assertIsNone(f.cpu.temperature_c)


if __name__ == "__main__":
    unittest.main()
