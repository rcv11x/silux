"""El árbol de sensores: agrupado, orden y nombres de los aparatos."""

import os
import pathlib
import tempfile
import unittest
from unittest import mock

from silux.model import (
    Board, CpuInfo, CpuType, Power, Sensor, SensorKind, Snapshot,
    short_brand, short_vendor,
)
from silux.providers import hwmon
from silux.providers.base import Draft
from silux.providers.derived import DerivedSensors
from silux.tracking import HISTORY_LENGTH, Tracker
from tests import qt

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


def _sensor(device: str, label: str, kind: SensorKind, value: float, order: int = 0) -> Sensor:
    return Sensor(key=f"{device}/{label}", chip="x", device=device,
                  label=label, kind=kind, value=value, order=order)


class TestNombres(unittest.TestCase):
    def test_el_fabricante_se_acorta(self):
        self.assertEqual(short_vendor("Micro-Star International Co., Ltd."), "MSI")
        self.assertEqual(short_vendor("ASUSTeK COMPUTER INC."), "ASUS")
        self.assertEqual(short_vendor("Fabricante Raro S.L."), "Fabricante Raro S.L.")
        self.assertIsNone(short_vendor(None))

    def test_la_marca_del_procesador_se_limpia(self):
        self.assertEqual(
            short_brand("Intel(R) Core(TM) i5-10400 CPU @ 2.90GHz"),
            "Intel Core i5-10400",
        )
        self.assertEqual(
            short_brand("AMD Ryzen 7 5800X 8-Core Processor"),
            "AMD Ryzen 7 5800X",
        )
        self.assertEqual(short_brand(None), "Procesador")

    def test_the_brand_in_sensors_is_the_one_of_every_page(self):
        # Sensores said «AMD Ryzen 7 155 w/ Radeon 740M Graphics» where the
        # rest of the window said «AMD Ryzen 7 155».
        from silux import render

        for brand in ("AMD Ryzen 7 155 w/ Radeon 740M Graphics",
                      "AMD Ryzen 5 5600G with Radeon Graphics",
                      "Intel(R) Core(TM) i5-10400 CPU @ 2.90GHz",
                      "AMD Ryzen 7 5800X3D 8-Core Processor"):
            with self.subTest(brand=brand):
                self.assertEqual(short_brand(brand), render.cpu_short_name(brand))
        self.assertEqual(short_brand("AMD Ryzen 7 155 w/ Radeon 740M Graphics"),
                         "AMD Ryzen 7 155")

    def test_nombre_de_la_placa(self):
        board = Board(vendor="Micro-Star International Co., Ltd.", name="H510M PRO-E")
        self.assertEqual(board.display_name, "MSI H510M PRO-E")
        self.assertIsNone(Board().display_name)


class TestArbol(unittest.TestCase):
    def _snapshot(self) -> Snapshot:
        sensores = (
            _sensor("Placa", "TMPIN0", SensorKind.TEMPERATURE, 34.0),
            _sensor("CPU", "Core #1", SensorKind.USAGE, 20.0, order=1),
            _sensor("CPU", "Core #0", SensorKind.USAGE, 10.0, order=0),
            _sensor("CPU", "Package", SensorKind.TEMPERATURE, 45.0),
            _sensor("CPU", "Vcore", SensorKind.VOLTAGE, 1.2),
            _sensor("CPU", "Paquete", SensorKind.POWER, 40.0),
        )
        return Snapshot(1, CpuInfo(), sensors=sensores)

    def test_agrupa_por_aparato_y_categoria(self):
        arbol = self._snapshot().sensor_tree()
        self.assertEqual(set(arbol), {"Placa", "CPU"})
        # Las categorías del árbol son claves de idioma: el nombre visible lo
        # pone la interfaz al montarlo.
        self.assertEqual(set(arbol["CPU"]),
                         {"cat.voltage", "cat.temperature", "cat.power", "cat.usage"})

    def test_las_ramas_van_de_lo_que_se_mira_a_lo_que_se_consulta(self):
        # Temperaturas, consumo y uso antes que las tensiones: con los
        # voltajes primero, la rama de una placa abría con nueve sin nombre.
        self.assertEqual(
            list(self._snapshot().sensor_tree()["CPU"]),
            ["cat.temperature", "cat.power", "cat.usage", "cat.voltage"],
        )

    def test_dentro_de_una_rama_manda_el_campo_order(self):
        uso = self._snapshot().sensor_tree()["CPU"]["cat.usage"]
        self.assertEqual([s.label for s in uso], ["Core #0", "Core #1"])

    def test_un_snapshot_sin_sensores_da_un_arbol_vacio(self):
        self.assertEqual(Snapshot(1, CpuInfo()).sensor_tree(), {})


class TestSensoresDerivados(unittest.TestCase):
    def _draft(self) -> Draft:
        draft = Draft()
        draft.types["general"] = {
            "key": "general", "label": "g", "cpus": [0, 1],
            "brand": "Intel(R) Core(TM) i5-10400 CPU @ 2.90GHz",
        }
        draft.logical[0] = {"index": 0, "core_id": 0, "package_id": 0,
                            "freq_hz": 2_900_000_000, "usage_percent": 30.0}
        draft.logical[1] = {"index": 1, "core_id": 1, "package_id": 0,
                            "freq_hz": 800_000_000, "usage_percent": 5.0}
        draft.cpu_extra["usage_percent"] = 17.5
        draft.cpu_extra["power"] = Power(package_w=40.0, core_w=36.0,
                                         limit_long_w=65.0, limit_short_w=115.0)
        return draft

    def test_convierte_relojes_uso_y_potencia_en_sensores(self):
        draft = self._draft()
        DerivedSensors().collect(draft)
        por_tipo = {}
        for sensor in draft.sensors:
            por_tipo.setdefault(sensor.kind, []).append(sensor)

        self.assertEqual(len(por_tipo[SensorKind.CLOCK]), 2)
        self.assertEqual(len(por_tipo[SensorKind.USAGE]), 3)      # total + dos núcleos
        self.assertEqual(len(por_tipo[SensorKind.POWER]), 2)      # paquete y núcleos

    def test_los_relojes_van_en_megahercios(self):
        draft = self._draft()
        DerivedSensors().collect(draft)
        reloj = next(s for s in draft.sensors if s.kind is SensorKind.CLOCK)
        self.assertEqual(reloj.value, 2900.0)
        self.assertEqual(reloj.unit, "MHz")

    def test_the_power_limits_are_no_alarm_levels(self):
        # PL2 as «critical» turned the turbo red, with «1 sensor en crítico»
        # in Home; where PL1 = PL2, without going through amber.
        draft = self._draft()
        draft.cpu_extra["power"] = Power(package_w=115.0, core_w=100.0,
                                         limit_long_w=65.0, limit_short_w=115.0)
        DerivedSensors().collect(draft)
        paquete = next(s for s in draft.sensors
                       if s.kind is SensorKind.POWER and s.label == "Paquete")
        self.assertIsNone(paquete.high)
        self.assertIsNone(paquete.critical)
        self.assertFalse(paquete.alarm)

    def test_todo_cuelga_del_nombre_corto_del_procesador(self):
        draft = self._draft()
        DerivedSensors().collect(draft)
        self.assertEqual({s.device for s in draft.sensors}, {"Intel Core i5-10400"})

    def test_sin_datos_no_inventa_sensores(self):
        draft = Draft()
        DerivedSensors().collect(draft)
        self.assertEqual(draft.sensors, [])


class TestSeguimiento(unittest.TestCase):
    def test_los_extremos_se_acumulan(self):
        tracker = Tracker()
        for valor in (40, 55, 38, 61, 47):
            tracker.update("t", valor)
        extremos = tracker.get("t")
        self.assertEqual((extremos.minimum, extremos.maximum), (38, 61))
        self.assertAlmostEqual(extremos.average, 48.2)
        self.assertEqual(extremos.last, 47)

    def test_los_nulos_se_ignoran(self):
        tracker = Tracker()
        tracker.update("t", None)
        self.assertIsNone(tracker.get("t"))

    def test_reiniciar(self):
        tracker = Tracker()
        tracker.update("a", 1)
        tracker.update("b", 2)
        tracker.reset("a")
        self.assertIsNone(tracker.get("a"))
        self.assertIsNotNone(tracker.get("b"))
        tracker.reset()
        self.assertEqual(len(tracker), 0)


@unittest.skipUnless(__import__("importlib").util.find_spec("PySide6"), "sin PySide6")
class TestWidgetDelArbol(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from PySide6.QtWidgets import QApplication

        cls.app = qt.app()

    def _tree(self):
        from silux.ui import theme
        from silux.ui.sensortree import SensorTree

        return SensorTree(theme.DARK)

    def test_construye_la_jerarquia(self):
        arbol = self._tree()
        snapshot = Snapshot(1, CpuInfo(), sensors=(
            _sensor("CPU", "Core 0", SensorKind.TEMPERATURE, 40.0),
            _sensor("CPU", "Core 1", SensorKind.TEMPERATURE, 42.0),
            _sensor("Placa", "Fan #1", SensorKind.FAN, 900.0),
        ))
        arbol.rebuild(snapshot.sensor_tree())
        self.assertEqual(arbol.topLevelItemCount(), 2)
        self.assertTrue(arbol.has("CPU/Core 0"))
        self.assertTrue(arbol.has("Placa/Fan #1"))

    def test_actualiza_sin_reconstruir(self):
        arbol = self._tree()
        snapshot = Snapshot(1, CpuInfo(), sensors=(
            _sensor("CPU", "Core 0", SensorKind.TEMPERATURE, 40.0),
        ))
        arbol.rebuild(snapshot.sensor_tree())
        item = arbol._rows["CPU/Core 0"]
        arbol.update_row("CPU/Core 0", ["41.0 °C", "40.0", "41.0", "40.5"])
        self.assertEqual(item.text(1), "41.0 °C")
        self.assertIs(arbol._rows["CPU/Core 0"], item)   # el mismo objeto

    def test_una_clave_desconocida_no_revienta(self):
        arbol = self._tree()
        arbol.rebuild({})
        arbol.update_row("no/existe", ["1", "2", "3", "4"])



class TestFam15hPowerCritIsTheTdp(unittest.TestCase):
    """fam15h_power publishes the processor's TDP as power1_crit. An A8-6410
    at 16.6 W, in turbo, read «1 sensor critical» against its 15 W."""

    def test_in_turbo_no_alarm_and_the_tdp_on_its_card(self):
        import json

        from silux import volcado
        from silux.collector import Collector

        average = "/sys/devices/pci0000:00/0000:00:18.4/hwmon/hwmon3/power1_average"
        folder = pathlib.Path(__file__).resolve().parent / "fixtures" / "equipos" / "a8-6410"
        with volcado.mounted(folder) as root:
            # Both readings at the report's 16.6 W, in microwatts.
            (root / average.lstrip("/")).write_text("16600000\n")
            recording = root / "grabado.json"
            data = json.loads(recording.read_text())
            data["segunda_lectura"][average] = "16600000"
            recording.write_text(json.dumps(data))
            collector = Collector()
            try:
                collector.snapshot()
                photo = collector.snapshot()
            finally:
                collector.close()
        power = [s for s in photo.sensors if s.chip == "fam15h_power"]
        self.assertEqual([(s.value, s.critical, s.alarm_level) for s in power],
                         [(16.6, None, "ok")])
        self.assertAlmostEqual(photo.cpu.power.tdp_w, 15.05, places=2)


if __name__ == "__main__":
    unittest.main()


class TestTrackerHistory(unittest.TestCase):
    """The recent series that feeds the curves of the sensor tree."""

    def test_the_series_is_bounded(self):
        """A monitor is left open for hours. Unbounded, a hundred sensors at
        a sample a second are thirty-six thousand values each in an
        afternoon, and the program grows until someone closes it. It keeps
        the minute it shows and the point going out by the left."""
        tracker = Tracker()
        for sample in range(HISTORY_LENGTH * 3):
            tracker.update("cpu", float(sample))
        history = tracker.get("cpu").history
        self.assertEqual(len(history), HISTORY_LENGTH + 1)
        # And what is left is the latest, not the first.
        self.assertEqual(history[-1], float(HISTORY_LENGTH * 3 - 1))

    def test_the_first_sample_already_counts(self):
        tracker = Tracker()
        tracker.update("cpu", 42.0)
        self.assertEqual(list(tracker.get("cpu").history), [42.0])

    def test_resetting_clears_the_curve_too(self):
        """The button says "reset min/max" and starts counting again: the old
        curve hanging from new extremes would show two stretches of time in
        the same row."""
        tracker = Tracker()
        for sample in range(10):
            tracker.update("cpu", float(sample))
        tracker.reset("cpu")
        self.assertIsNone(tracker.get("cpu"))

    def test_a_missing_value_doesnt_enter_the_curve(self):
        """A sensor that stops answering doesn't draw a zero: there is no
        datum."""
        tracker = Tracker()
        tracker.update("cpu", 50.0)
        tracker.update("cpu", None)
        self.assertEqual(list(tracker.get("cpu").history), [50.0])


class TestAQuienPerteneceUnSensor(unittest.TestCase):
    """El nombre del aparato bajo el que cuelga cada sensor de hwmon."""

    def setUp(self):
        import tempfile
        self._tmp = tempfile.TemporaryDirectory()
        self.raiz = pathlib.Path(self._tmp.name)
        self.addCleanup(self._tmp.cleanup)

    def _dispositivo(self, ruta: pathlib.Path) -> pathlib.Path:
        """Un directorio que sysfs reconocería como dispositivo."""
        ruta.mkdir(parents=True, exist_ok=True)
        (ruta / "uevent").write_text("", encoding="utf-8")
        return ruta

    def test_el_sensor_de_una_tarjeta_de_red_lleva_su_interfaz(self):
        from silux.providers.hwmon import _net_name

        tarjeta = self._dispositivo(self.raiz / "devices" / "pci0000:00" / "0000:04:00.0")
        (tarjeta / "net" / "enp4s0").mkdir(parents=True)
        hwmon = self.raiz / "hwmon0"
        hwmon.mkdir()
        (hwmon / "device").symlink_to(tarjeta)

        self.assertEqual(_net_name(hwmon), "Red (enp4s0)")

    def test_un_sensor_virtual_no_acaba_colgado_del_bucle_local(self):
        """Subiendo a ciegas se llegaba a `/sys/devices/virtual`, que también
        tiene un `net/` dentro —con `lo`— y un ThinkPad enseñaba el loopback a
        34 °C. El bucle local no tiene con qué calentarse."""
        from silux.providers.hwmon import _net_name

        virtual = self.raiz / "devices" / "virtual"
        (virtual / "net" / "lo").mkdir(parents=True)
        zona = self._dispositivo(virtual / "thermal" / "thermal_zone0")
        hwmon = self.raiz / "hwmon1"
        hwmon.mkdir()
        (hwmon / "device").symlink_to(zona)

        self.assertIsNone(_net_name(hwmon))

    def test_sube_por_el_bus_hasta_la_tarjeta(self):
        """El sensor de una Realtek cuelga del bus MDIO, no de la tarjeta."""
        from silux.providers.hwmon import _net_name

        tarjeta = self._dispositivo(self.raiz / "0000:04:00.0")
        (tarjeta / "net" / "enp4s0").mkdir(parents=True)
        mdio = self._dispositivo(tarjeta / "mdio_bus" / "r8169-4-200")
        hwmon = self.raiz / "hwmon2"
        hwmon.mkdir()
        (hwmon / "device").symlink_to(mdio)

        self.assertEqual(_net_name(hwmon), "Red (enp4s0)")


class TestNombresDeAlimentacion(unittest.TestCase):
    """Lo que un portátil publica como chip y salía en crudo en el árbol."""

    def test_una_bateria_se_llama_bateria(self):
        from silux.providers.hwmon import _power_supply_name

        self.assertEqual(_power_supply_name("BAT0"), "Batería")

    def test_la_segunda_bateria_se_distingue(self):
        from silux.providers.hwmon import _power_supply_name

        self.assertEqual(_power_supply_name("BAT1"), "Batería 2")

    def test_el_puerto_usbc_no_lleva_el_nombre_del_kernel(self):
        """`ucsi_source_psy_USBC000:001` no lo reconoce nadie en un árbol."""
        from silux.providers.hwmon import _power_supply_name

        self.assertEqual(
            _power_supply_name("ucsi_source_psy_USBC000:001"),
            "Puerto USB-C")

    def test_lo_que_sigue_a_usbc_no_es_un_numero_de_puerto(self):
        """Es un identificador de ACPI. Numerarlo daba «Puerto USB-C 2» en un
        portátil que tiene uno solo."""
        from silux.providers.hwmon import _power_supply_name

        self.assertEqual(
            _power_supply_name("ucsi_source_psy_USBC000:002"),
            "Puerto USB-C")

    def test_un_chip_normal_no_se_toca(self):
        from silux.providers.hwmon import _power_supply_name

        for chip in ("coretemp", "nct6798", "thinkpad", "amdgpu", "nvme"):
            with self.subTest(chip=chip):
                self.assertIsNone(_power_supply_name(chip))

    def test_de_una_fuente_externa_no_se_avisa(self):
        """Un puerto USB-C sin nada conectado marca 0 V, y eso queda por
        debajo de cualquier mínimo que declare el chip: un ThinkPad tenía un
        aviso permanente por llevar el cargador desenchufado."""
        from silux.model import SensorKind
        from silux.providers.hwmon import _thresholds

        limites = _thresholds(SensorKind.VOLTAGE, 4.0, 20.0, 22.0,
                            "ucsi_source_psy_USBC000:001")
        self.assertEqual(limites, {"low": None, "high": None, "critical": None})

    def test_un_chip_de_verdad_conserva_sus_umbrales(self):
        from silux.model import SensorKind
        from silux.providers.hwmon import _thresholds

        limites = _thresholds(SensorKind.VOLTAGE, 1.0, 1.5, 1.6, "nct6798")
        self.assertEqual(limites["high"], 1.5)


class TestLevelOfATemperature(unittest.TestCase):
    """Normal, amber from its max and red from its crit: no tint by nearness
    to a limit, and no colour without limits the part declares."""

    def _temp(self, valor, high=None, crit=None):
        from silux.model import Sensor, SensorKind

        return Sensor(key="t", chip="c", device="d", label="l",
                      kind=SensorKind.TEMPERATURE, value=valor,
                      high=high, critical=crit)

    def test_below_its_max_it_is_normal(self):
        self.assertEqual(self._temp(83.9, high=84.0, crit=100.0).alarm_level, "ok")

    def test_amber_from_its_max_and_red_from_its_crit(self):
        self.assertEqual(self._temp(84.0, high=84.0, crit=100.0).alarm_level, "alto")
        self.assertEqual(self._temp(100.0, high=84.0, crit=100.0).alarm_level, "crítico")

    def test_max_and_crit_the_same_go_straight_to_red(self):
        # As a 970 EVO Plus declares them: 84.85 and 84.85.
        self.assertEqual(self._temp(84.8, high=84.85, crit=84.85).alarm_level, "ok")
        self.assertEqual(self._temp(84.85, high=84.85, crit=84.85).alarm_level, "crítico")

    def test_without_limits_no_level(self):
        self.assertEqual(self._temp(120.0).alarm_level, "ok")

    def test_without_a_reading_no_level(self):
        self.assertEqual(self._temp(None, crit=90.0).alarm_level, "ok")

    def test_limits_nobody_filled_are_none(self):
        # 0xFFFF K, 0 K and 0, as chips leave them.
        for garbage in (65261.85, -273.15, 0.0, 250.0):
            with self.subTest(limit=garbage):
                self.assertEqual(self._temp(70.0, high=garbage, crit=garbage).alarm_level, "ok")
                self.assertEqual(self._temp(300.0, high=garbage).alarm_level, "ok")



class TestLaBateriaNoSaleDosVeces(unittest.TestCase):
    """En un portátil, la batería cuelga de hwmon y de power_supply.

    Lo trajo un ThinkPad T14: el árbol enseñaba «Alimentación · BAT0» y
    «Batería» como dos aparatos distintos con exactamente las mismas cifras
    —11,384 V y 9,1 W— y los dos puertos USB-C repetidos igual. De 55 sensores,
    seis estaban contados dos veces.

    Se queda la lectura de `power_supply` porque ahí el kernel dice qué es cada
    archivo: sale «Tensión» y no «Tensión 0», que es como lo nombra hwmon.
    """

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.raiz = pathlib.Path(self._tmp.name)
        self.addCleanup(self._tmp.cleanup)
        parche = mock.patch.object(hwmon, "POWER_SUPPLY", self.raiz)
        parche.start()
        self.addCleanup(parche.stop)

    def _energia(self, nombre, **campos):
        carpeta = self.raiz / nombre
        carpeta.mkdir(parents=True, exist_ok=True)
        for clave, valor in campos.items():
            (carpeta / clave).write_text(f"{valor}\n", encoding="utf-8")

    def test_un_chip_que_también_está_en_power_supply_se_salta(self):
        self._energia("BAT0", voltage_now=11_384_000, power_now=9_100_000)
        self.assertTrue(hwmon._also_in_power_supply("BAT0"))

    def test_un_chip_normal_no(self):
        self.assertFalse(hwmon._also_in_power_supply("coretemp"))

    def test_una_carpeta_sin_los_valores_no_cuenta(self):
        """Si power_supply no publica nada legible, saltarse el chip de hwmon
        perdería el dato en vez de deduplicarlo."""
        self._energia("BAT9", capacity=80)
        self.assertFalse(hwmon._also_in_power_supply("BAT9"))

    def test_el_puerto_usbc_también_se_deduplica(self):
        self._energia("ucsi-source-psy-USBC000:001", voltage_now=0,
                      current_now=0)
        self.assertTrue(
            hwmon._also_in_power_supply("ucsi-source-psy-USBC000:001"))


class TestEverySensorItsOwnKey(unittest.TestCase):
    """Two drives of one driver shared their keys: one row in the tree for
    both, and one peak and one average mixing two disks."""

    def test_in_every_dump(self):
        from tests.test_equipos import foto, volcados

        for carpeta in volcados():
            with self.subTest(dump=carpeta.name):
                keys = [s.key for s in foto(carpeta)[0].sensors]
                self.assertEqual(len(keys), len(set(keys)))

    def test_two_nvme_by_the_controller_each_hangs_from(self):
        from tests.test_equipos import EQUIPOS, foto

        keys = {s.key for s in foto(EQUIPOS / "5800x3d")[0].sensors if s.chip == "nvme"}
        self.assertTrue({"nvme-nvme0/temp1", "nvme-nvme1/temp1"} <= keys)
