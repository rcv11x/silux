"""Las gráficas, contra un /sys falso.

Aquí importa más que en ningún otro sitio poder inventarse el hardware: nadie
tiene delante a la vez una AMD dedicada, una Intel integrada y una NVIDIA con
el driver propietario, y los tres casos se comportan de forma distinta. Cada
uno se monta como un árbol de ficheros y se comprueba qué saca el proveedor.

Varias de estas pruebas nacieron de fallos reales encontrados con la tarjeta
delante, y están escritas para que no vuelvan.
"""

import pathlib
import tempfile
import unittest
from unittest import mock

from silux import i18n, render
from silux.i18n import _
from silux.model import (Display, Gpu, GpuClocks, GpuMemory, Need, Note,
                         PcieLink)
from silux.providers import drm
from silux.providers.base import Draft
from tests.test_edid import construir as construir_edid
from tests import muestras, qt


def _write(path: pathlib.Path, value: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(f"{value}\n", encoding="utf-8")


def _write_bytes(path: pathlib.Path, value: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(value)


class BancoDrm(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = pathlib.Path(self._tmp.name)
        patch = mock.patch.object(drm, "SYS_DRM", str(self.root))
        patch.start()
        self.addCleanup(patch.stop)
        # The bus too: otherwise it lists the cards of whoever runs the suite.
        bus = mock.patch.object(drm, "SYS_PCI", str(self.root / "bus"))
        bus.start()
        self.addCleanup(bus.stop)
        # And the running modes, which come from /dev/dri: no card there.
        modes = mock.patch.object(drm.drmmode, "active_modes", return_value=None)
        modes.start()
        self.addCleanup(modes.stop)
        self.addCleanup(self._tmp.cleanup)

    def tarjeta(self, numero: int, ranura: str = "0000:03:00.0",
                **campos: str) -> pathlib.Path:
        """Un nodo cardN con su nodo PCI detrás.

        `ranura` importa para distinguir una integrada de una dedicada: la de
        Intel vive siempre en 0000:00:02.0 y una tarjeta aparte va detrás de
        un puente, en otro bus.
        """
        real = self.root / "pci0000:00" / ranura
        real.mkdir(parents=True, exist_ok=True)
        for nombre, valor in campos.items():
            _write(real / nombre, valor)
        enlace = self.root / f"card{numero}" / "device"
        enlace.parent.mkdir(parents=True, exist_ok=True)
        if not enlace.exists():
            enlace.symlink_to(real)
        (real / "driver").parent.mkdir(parents=True, exist_ok=True)
        return enlace

    def cadena_pcie(self, numero: int, eslabones) -> None:
        """Monta la GPU al final de una cadena real de puentes PCI.

        `eslabones` va del puerto raíz hacia la tarjeta, con la velocidad y la
        anchura negociadas de cada uno.
        """
        ruta = self.root / "pci0000:00"
        for direccion, velocidad, ancho in eslabones:
            ruta = ruta / direccion
            _write(ruta / "current_link_speed", f"{velocidad} GT/s PCIe")
            _write(ruta / "max_link_speed", f"{velocidad} GT/s PCIe")
            _write(ruta / "current_link_width", str(ancho))
            _write(ruta / "max_link_width", str(ancho))
        enlace = self.root / f"card{numero}" / "device"
        enlace.parent.mkdir(parents=True, exist_ok=True)
        if enlace.is_symlink() or enlace.exists():
            for hijo in sorted(enlace.rglob("*"), reverse=True):
                hijo.unlink() if hijo.is_file() else None
        return ruta

    def conector(self, tarjeta: int, nombre: str, estado: str,
                 modos: str = "", habilitado: str = "disabled") -> None:
        base = self.root / f"card{tarjeta}-{nombre}"
        _write(base / "status", estado)
        _write(base / "enabled", habilitado)
        if modos:
            _write(base / "modes", modos)

    def recolectar(self) -> Draft:
        draft = Draft()
        drm.DrmGpus().collect(draft)
        drm.GpuState().collect(draft)
        return draft


class TestAmdCompleta(BancoDrm):
    """Una Radeon dedicada, que es la que más cosas publica."""

    def setUp(self):
        super().setUp()
        # A propósito es card1 y no card0: en una máquina con una sola gráfica
        # dedicada el kernel la numera así, y dar por hecho que el índice de la
        # lista es el número del nodo dejaba sin leer todo lo dinámico.
        dispositivo = self.tarjeta(
            1,
            vendor="0x1002", device="0x7550",
            subsystem_vendor="0x148c", subsystem_device="0x2435",
            revision="0xc0", boot_vga="1",
            vbios_version="113-EXT108779-100", unique_id="0000000000000000",
            current_link_speed="32.0 GT/s PCIe", current_link_width="16",
            max_link_speed="32.0 GT/s PCIe", max_link_width="16",
            mem_info_vram_total="17095983104", mem_info_vram_used="2108162048",
            mem_info_vis_vram_total="17095983104", mem_info_gtt_total="16782372864",
            mem_info_gtt_used="402334464", mem_info_vram_vendor="hynix",
            gpu_busy_percent="13", mem_busy_percent="4", vcn_busy_percent="0",
            pp_dpm_sclk="0: 500Mhz \n1: 1150Mhz *\n2: 2520Mhz ",
            pp_dpm_mclk="0: 96Mhz \n1: 1258Mhz *",
            power_dpm_force_performance_level="auto",
        )
        hwmon = dispositivo / "hwmon" / "hwmon3"
        for nombre, valor in (
            ("temp1_label", "edge"), ("temp1_input", "47000"),
            ("temp2_label", "junction"), ("temp2_input", "49000"),
            ("temp3_label", "mem"), ("temp3_input", "66000"),
            ("freq1_label", "sclk"), ("freq1_input", "1038000000"),
            ("freq2_label", "mclk"), ("freq2_input", "1258000000"),
            ("in0_label", "vddgfx"), ("in0_input", "695"),
            ("power1_average", "48000000"), ("power1_cap", "340000000"),
            ("fan1_input", "1200"), ("pwm1", "128"), ("pwm1_max", "255"),
        ):
            _write(hwmon / nombre, valor)

        self.conector(1, "DP-1", "connected", "2560x1440\n1920x1080")
        self.conector(1, "DP-2", "disconnected")
        self.conector(1, "Writeback-1", "unknown")

    def test_encuentra_la_tarjeta_aunque_el_nodo_no_sea_card0(self):
        gpus = self.recolectar().freeze().gpus
        self.assertEqual(len(gpus), 1)
        self.assertEqual(gpus[0].drm_node, "card1")

    def test_identidad(self):
        gpu = self.recolectar().freeze().gpus[0]
        self.assertEqual(gpu.vendor, "AMD")
        self.assertEqual(gpu.pci_id, "1002:7550")
        self.assertEqual(gpu.subsystem_id, "148C:2435")
        self.assertEqual(gpu.vbios, "113-EXT108779-100")
        self.assertTrue(gpu.primary)
        self.assertFalse(gpu.integrated)

    def test_memoria(self):
        gpu = self.recolectar().freeze().gpus[0]
        self.assertEqual(gpu.memory.total_bytes, 17095983104)
        self.assertEqual(gpu.memory.used_bytes, 2108162048)
        self.assertEqual(gpu.memory.vendor, "hynix")
        self.assertAlmostEqual(gpu.memory.used_percent, 12.3, places=1)
        # Toda la VRAM es visible: la BAR está redimensionada.
        self.assertTrue(gpu.memory.resizable_bar)

    def test_enlace_pcie(self):
        gpu = self.recolectar().freeze().gpus[0]
        self.assertEqual(gpu.link.generation, 5)
        self.assertEqual(gpu.link.current_width, 16)
        self.assertFalse(gpu.link.downgraded)
        self.assertEqual(render.pcie_link(gpu.link), "PCIe 5.0 × 16")

    def test_relojes_y_tabla_dpm(self):
        gpu = self.recolectar().freeze().gpus[0]
        # La instantánea la manda hwmon, no el escalón marcado.
        self.assertEqual(gpu.clocks.core_hz, 1_038_000_000)
        self.assertEqual(gpu.clocks.core_max_hz, 2_520_000_000)
        self.assertEqual([n.hz for n in gpu.clocks.core_levels],
                         [500_000_000, 1_150_000_000, 2_520_000_000])
        self.assertEqual([n.index for n in gpu.clocks.core_levels if n.active], [1])

    def test_sensores_por_etiqueta(self):
        gpu = self.recolectar().freeze().gpus[0]
        self.assertEqual((gpu.temp_c, gpu.hotspot_c, gpu.memory_temp_c), (47.0, 49.0, 66.0))
        self.assertEqual(gpu.power_w, 48.0)
        self.assertEqual(gpu.power_cap_w, 340.0)
        self.assertEqual(gpu.fan_rpm, 1200)
        self.assertAlmostEqual(gpu.fan_percent, 50.2, places=1)
        self.assertEqual(gpu.voltage_v, 0.695)

    def test_salidas_de_video(self):
        gpu = self.recolectar().freeze().gpus[0]
        # Writeback no es una salida: es un destino interno del compositor.
        self.assertEqual([d.connector for d in gpu.displays], ["DP-1", "DP-2"])
        self.assertEqual(gpu.connected_displays[0].preferred_resolution, "2560 × 1440")


class TestEnlacePcieReal(BancoDrm):
    """El enlace que vale es el del eslabón más lento, no el de la tarjeta."""

    def test_el_conmutador_interno_no_manda(self):
        # Una RX 9070 XT en una X570: por dentro negocia a 32 GT/s, pero con el
        # sistema habla a 16. Leyendo solo el nodo de la GPU salía «PCIe 5.0» en
        # una placa que no tiene PCIe 5.0.
        destino = self.cadena_pcie(1, [
            ("0000:00:03.1", "16.0", 16),   # puerto raíz de la CPU
            ("0000:0a:00.0", "16.0", 16),   # conmutador de la tarjeta, lado de fuera
            ("0000:0b:00.0", "32.0", 16),   # conmutador, lado de dentro
            ("0000:0c:00.0", "32.0", 16),   # la GPU
        ])
        _write(destino / "vendor", "0x1002")
        _write(destino / "device", "0x7550")
        (self.root / "card1" / "device").symlink_to(destino)

        gpu = self.recolectar().freeze().gpus[0]
        self.assertEqual(gpu.link.generation, 4)
        self.assertEqual(gpu.link.max_generation, 4)
        self.assertEqual(render.pcie_link(gpu.link), "PCIe 4.0 × 16")

    def test_un_ancho_recortado_se_nota(self):
        destino = self.cadena_pcie(1, [
            ("0000:00:03.1", "16.0", 4),    # ranura de solo cuatro carriles
            ("0000:0c:00.0", "16.0", 16),
        ])
        _write(destino / "vendor", "0x1002")
        _write(destino / "device", "0x7550")
        (self.root / "card1" / "device").symlink_to(destino)

        gpu = self.recolectar().freeze().gpus[0]
        self.assertEqual(gpu.link.current_width, 4)


class TestFormatosQueCambian(BancoDrm):
    """Lo que amdgpu escribe no siempre tiene la forma que uno espera."""

    def test_la_gpu_dormida_marca_su_escalon_con_una_letra(self):
        # RDNA3 y RDNA4 escriben «S:» —de sleep— en vez de un índice cuando la
        # tarjeta está en reposo profundo. Con el patrón anterior, esa línea se
        # colaba como escalón número cero y descuadraba la tabla entera. Va
        # aparte: es el reloj de ahora, no un escalón.
        self.tarjeta(0, vendor="0x1002", device="0x7550",
                     pp_dpm_sclk="S: 0Mhz *\n1: 500Mhz \n2: 2520Mhz ")
        gpu = self.recolectar().freeze().gpus[0]
        niveles = gpu.clocks.core_levels
        self.assertEqual([n.index for n in niveles if not n.deep_sleep], [1, 2])
        self.assertEqual([(n.hz, n.active) for n in niveles if n.deep_sleep], [(0, True)])
        self.assertEqual(gpu.clocks.core_max_hz, 2_520_000_000)

    def test_cero_megahercios_es_una_respuesta_no_una_ausencia(self):
        # Una tarjeta parada del todo marca 0. Con `or` se descartaba y se
        # acababa enseñando un guion en lugar de la lectura más interesante.
        dispositivo = self.tarjeta(0, vendor="0x1002", device="0x7550")
        hwmon = dispositivo / "hwmon" / "hwmon0"
        _write(hwmon / "freq1_label", "sclk")
        _write(hwmon / "freq1_input", "0")
        gpu = self.recolectar().freeze().gpus[0]
        self.assertEqual(gpu.clocks.core_hz, 0)

    def test_gigahercios_en_la_tabla(self):
        self.tarjeta(0, vendor="0x1002", device="0x7550", pp_dpm_mclk="0: 1.25Ghz *")
        gpu = self.recolectar().freeze().gpus[0]
        self.assertEqual(gpu.clocks.memory_max_hz, 1_250_000_000)


class TestOtrosDrivers(BancoDrm):
    def test_una_intel_integrada(self):
        self.tarjeta(0, ranura="0000:00:02.0", vendor="0x8086", device="0x9bc4",
                     gt_cur_freq_mhz="350", gt_max_freq_mhz="1150")
        gpu = self.recolectar().freeze().gpus[0]
        self.assertEqual(gpu.vendor, "Intel")
        # La integrada de Intel vive en la función 0 del dispositivo 2 del
        # bus 0, siempre. Antes se decidía por no tener VRAM, y eso confundía
        # «no se pudo leer» con «no tiene».
        self.assertTrue(gpu.integrated)
        self.assertEqual(gpu.clocks.core_hz, 350_000_000)
        self.assertEqual(gpu.clocks.core_max_hz, 1_150_000_000)

    def test_las_frecuencias_del_silicio_de_una_intel(self):
        """RP0, RP1 y RPn, con los valores de una UHD 630."""
        self.tarjeta(0, ranura="0000:00:02.0", vendor="0x8086", device="0x9bc8",
                     gt_cur_freq_mhz="350", gt_max_freq_mhz="1100", gt_min_freq_mhz="350",
                     gt_RP0_freq_mhz="1100", gt_RP1_freq_mhz="350", gt_RPn_freq_mhz="350")
        relojes = self.recolectar().freeze().gpus[0].clocks
        self.assertEqual((relojes.silicon_min_hz, relojes.efficient_hz, relojes.silicon_max_hz),
                         (350_000_000, 350_000_000, 1_100_000_000))
        self.assertEqual((relojes.core_min_hz, relojes.core_max_hz),
                         (350_000_000, 1_100_000_000))

    def test_una_nvidia_propietaria_se_explica(self):
        dispositivo = self.tarjeta(0, vendor="0x10de", device="0x2684")
        (dispositivo / "driver").symlink_to(self.root / "nvidia")
        (self.root / "nvidia").mkdir(parents=True, exist_ok=True)

        draft = self.recolectar()
        gpu = draft.freeze().gpus[0]
        self.assertEqual(gpu.vendor, "NVIDIA")
        # No se esconde la tarjeta: se dice por qué viene medio vacía.
        self.assertTrue(any(n.path.startswith("gpus.") for n in draft.notes))

    def test_sin_ninguna_grafica_lo_dice(self):
        draft = self.recolectar()
        self.assertEqual(draft.freeze().gpus, ())
        self.assertEqual([n.path for n in draft.notes], ["gpus"])


class TestMonitoresPorEdid(BancoDrm):
    """La chapa del monitor cuelga de la salida a la que está enchufado."""

    def setUp(self):
        super().setUp()
        self.tarjeta(0, vendor="0x1002", device="0x7550")
        self.conector(0, "DP-1", "connected", "1920x1080")
        # El EDID dice 2560×1440; `modes` dice otra cosa. Manda el EDID.
        _write_bytes(self.root / "card0-DP-1" / "edid",
                     construir_edid(nombre="AORUS FO27Q2", nativo=(2560, 1440),
                                    refresco=(48, 240)))
        self.conector(0, "HDMI-A-1", "disconnected")

    def test_identifica_el_monitor(self):
        salida = self.recolectar().freeze().gpus[0].displays[0]
        self.assertIsNotNone(salida.monitor)
        self.assertEqual(salida.monitor.model, "AORUS FO27Q2")
        self.assertEqual(salida.monitor.refresh_range, "48–240 Hz")

    def test_el_edid_manda_sobre_la_lista_de_modos(self):
        salida = self.recolectar().freeze().gpus[0].displays[0]
        self.assertEqual(salida.preferred_resolution, "2560 × 1440")

    def test_una_salida_libre_no_tiene_monitor(self):
        salidas = {d.connector: d for d in self.recolectar().freeze().gpus[0].displays}
        self.assertIsNone(salidas["HDMI-A-1"].monitor)

    def test_un_edid_corrupto_no_estropea_la_salida(self):
        _write_bytes(self.root / "card0-DP-1" / "edid", b"\x00" * 128)
        salida = self.recolectar().freeze().gpus[0].displays[0]
        self.assertIsNone(salida.monitor)
        self.assertTrue(salida.connected)     # sigue estando enchufada


class TestPantallasBajoWayland(BancoDrm):
    """El `enabled` de sysfs no dice lo que parece decir."""

    def test_una_pantalla_encendida_puede_figurar_como_deshabilitada(self):
        # Con un compositor Wayland al mando del modeset, sysfs marca
        # «disabled» en pantallas que están funcionando delante de uno. Por eso
        # el resumen habla de lo que hay enchufado y no de lo que está en uso.
        self.tarjeta(0, vendor="0x1002", device="0x7550")
        self.conector(0, "DP-1", "connected", "2560x1440", habilitado="disabled")
        gpu = self.recolectar().freeze().gpus[0]
        salida = gpu.displays[0]
        self.assertTrue(salida.connected)
        self.assertFalse(salida.enabled)
        # Its running mode isn't asked here: the preferred one, named so.
        self.assertEqual(render.display_summary(salida),
                         _("gpu.display.preferred.only").format(res="2560 × 1440"))


class TestRenderDeGraficos(unittest.TestCase):
    def test_enlace_a_medio_gas(self):
        enlace = PcieLink(current_speed_gts=2.5, current_width=16,
                         max_speed_gts=32.0, max_width=16)
        self.assertTrue(enlace.downgraded)
        self.assertEqual(render.pcie_link(enlace), "PCIe 1.0 × 16")
        self.assertIn("PCIe 5.0 × 16", render.pcie_note(enlace))

    def test_una_velocidad_que_no_es_de_ninguna_generacion(self):
        enlace = PcieLink(current_speed_gts=7.0, current_width=8)
        self.assertIsNone(enlace.generation)
        self.assertEqual(render.pcie_link(enlace), "7 GT/s × 8")

    def test_sin_enlace_no_se_inventa_nada(self):
        self.assertEqual(render.pcie_link(PcieLink()), render.DASH)
        self.assertIsNone(render.pcie_note(PcieLink()))

    def test_resumen_de_memoria(self):
        memoria = GpuMemory(total_bytes=16 * 1024**3, used_bytes=4 * 1024**3)
        self.assertEqual(render.gpu_memory_summary(memoria), "4 GiB de 16 GiB   (25 %)")
        self.assertEqual(render.gpu_memory_summary(GpuMemory()), render.DASH)

    def test_ventana_fija_de_la_bar(self):
        # Sin Resizable BAR la CPU solo ve los 256 MB de siempre.
        estrecha = GpuMemory(total_bytes=16 * 1024**3, visible_bytes=256 * 1024**2)
        self.assertFalse(estrecha.resizable_bar)
        self.assertIsNone(GpuMemory().resizable_bar)

    def test_salida_sin_nada_enchufado(self):
        self.assertEqual(render.display_summary(Display(connector="HDMI-A-1")),
                         "sin conectar")


if __name__ == "__main__":
    unittest.main()


class TestUnidadesDeProceso(unittest.TestCase):
    """Cada fabricante cuenta las suyas y no son equivalentes.

    Una unidad de cómputo de AMD agrupa decenas de núcleos como los que NVIDIA
    cuenta de uno en uno. Enseñar «64 CU» y «2048 CU» con la misma etiqueta
    hacía creer que la segunda tarjeta tiene treinta veces más de lo mismo.
    """

    def test_amd_cuenta_unidades_de_computo(self):
        from silux.model import Gpu
        gpu = Gpu(vendor="AMD", compute_units=64)
        self.assertEqual(render.compute_units(gpu), "64 unidades de cómputo")
        self.assertEqual(render.compute_units_short(gpu), "64 CU")

    def test_nvidia_cuenta_nucleos_cuda(self):
        from silux.model import Gpu
        gpu = Gpu(vendor="NVIDIA", compute_units=2048)
        self.assertEqual(render.compute_units(gpu), "2048 núcleos CUDA")
        self.assertEqual(render.compute_units_short(gpu), "2048 CUDA")

    def test_intel_cuenta_unidades_de_ejecucion(self):
        from silux.model import Gpu
        gpu = Gpu(vendor="Intel", compute_units=96)
        self.assertEqual(render.compute_units_short(gpu), "96 EU")

    def test_un_fabricante_desconocido_no_se_inventa_la_unidad(self):
        from silux.model import Gpu
        gpu = Gpu(vendor="Matrox", compute_units=8)
        self.assertEqual(render.compute_units(gpu), "8 unidades de proceso")

    def test_sin_dato_no_hay_insignia(self):
        from silux.model import Gpu
        self.assertIsNone(render.compute_units_short(Gpu(vendor="AMD")))
        self.assertEqual(render.compute_units(Gpu(vendor="AMD")), render.DASH)


class TestTipoYBusDeMemoria(unittest.TestCase):
    def test_van_por_separado(self):
        # Juntarlos hacía que una tarjeta sin tipo conocido enseñara «128 bits»
        # en un campo llamado «Tipo».
        memoria = GpuMemory(kind="GDDR6", bus_bits=256)
        self.assertEqual(render.vram_kind(memoria), "GDDR6")
        self.assertEqual(render.vram_bus(memoria), "256 bits")

    def test_solo_el_bus(self):
        memoria = GpuMemory(bus_bits=128)
        self.assertEqual(render.vram_kind(memoria), render.DASH)
        self.assertEqual(render.vram_bus(memoria), "128 bits")

    def test_sin_nada(self):
        self.assertEqual(render.vram_kind(GpuMemory()), render.DASH)
        self.assertEqual(render.vram_bus(GpuMemory()), render.DASH)


class TestIntegradaODedicada(unittest.TestCase):
    """Una tarjeta dedicada cuya VRAM no se puede leer sigue siendo dedicada.

    El caso salió de una GeForce GTX 1050 Mobile con el driver nouveau, que
    no publica la memoria en sysfs. Como la clasificación miraba si había
    VRAM, la tarjeta aparecía marcada como integrada, que es lo contrario de
    lo que es. Y por el mismo motivo al revés: una APU reserva un trozo de la
    RAM del sistema y parecía tener memoria propia.
    """

    def _clasificar(self, **gpu):
        from silux.providers.drm import _is_integrated
        return _is_integrated(gpu)

    def test_una_nvidia_nunca_es_integrada(self):
        """Aunque no se le lea la memoria, como pasa con nouveau."""
        self.assertIs(self._clasificar(
            vendor="NVIDIA", pci_slot="0000:01:00.0", driver="nouveau"), False)

    def test_la_intel_del_bus_cero_si(self):
        self.assertIs(self._clasificar(
            vendor="Intel", pci_slot="0000:00:02.0"), True)

    def test_pero_una_intel_en_otro_bus_no(self):
        """Una Arc dedicada va detrás de un puente, como cualquier tarjeta."""
        self.assertIs(self._clasificar(
            vendor="Intel", pci_slot="0000:03:00.0"), False)

    def test_en_amd_manda_el_ioctl(self):
        """El bit FUSION lo pone el driver y no admite interpretación."""
        self.assertIs(self._clasificar(
            vendor="AMD", pci_slot="0000:05:00.0", _is_apu=True), True)
        self.assertIs(self._clasificar(
            vendor="AMD", pci_slot="0000:0c:00.0", _is_apu=False), False)

    def test_una_apu_con_su_trozo_de_ram_no_pasa_por_dedicada(self):
        """512 MB reservados de la RAM del sistema parecen memoria propia."""
        self.assertIs(self._clasificar(
            vendor="AMD", pci_slot="0000:05:00.0", _is_apu=True,
            memory_total=512 * 1024**2), True)

    def test_an_nvidia_chipset_gpu_is_integrated(self):
        # nForce, MCP7x and ION use the system's RAM; pci.ids names them by
        # the chipset's codename (hwdata 0.414): «C61 [GeForce 6150SE nForce
        # 430]», «C79 [ION]», «MCP89 [GeForce 320M]». No dump has one.
        for codename in ("C51PV", "C61", "C68", "C73", "C77", "C79", "MCP79", "MCP7A", "MCP89"):
            with self.subTest(codename):
                self.assertIs(self._clasificar(vendor="NVIDIA", pci_slot="0000:02:00.0",
                                               driver="nouveau", codename=codename), True)
        # A card's codename is its GPU's.
        for codename in ("G96C", "G98M", "GT218", "GA104", "AD107M"):
            with self.subTest(codename):
                self.assertIs(self._clasificar(vendor="NVIDIA", pci_slot="0000:01:00.0",
                                               driver="nouveau", codename=codename), False)

    def test_an_intel_virtual_function_is_integrated(self):
        # SR-IOV's virtual functions of the iGPU, at 00:02.1 to 00:02.7.
        self.assertIs(self._clasificar(vendor="Intel", pci_slot="0000:00:02.3"), True)

    def test_an_intel_gpu_elsewhere_without_hwmon_is_unknown(self):
        # i915 and xe register hwmon only on a dedicated card: an i915 GPU
        # off 00:02 without it may be an iGPU passed through to a virtual
        # machine. Not dedicated by elimination. No dump has one.
        import pathlib
        import tempfile

        from silux.providers.drm import _is_integrated

        with tempfile.TemporaryDirectory() as folder:
            device = pathlib.Path(folder) / "0000:01:00.0"
            device.mkdir()
            gpu = dict(vendor="Intel", pci_slot=device.name, driver="i915")
            self.assertIsNone(_is_integrated(gpu, device))
            (device / "hwmon" / "hwmon3").mkdir(parents=True)
            self.assertIs(_is_integrated(gpu, device), False)

    def test_lo_que_no_se_sabe_se_queda_sin_saber(self):
        """Mejor no decirlo que decirlo por descarte."""
        self.assertIsNone(self._clasificar(vendor="Matrox", pci_slot="0000:04:00.0"))
        self.assertIsNone(self._clasificar(vendor="AMD", pci_slot="0000:05:00.0"))


class TestFrecuenciasIntel(BancoDrm):
    """Las frecuencias de una Intel integrada, se llamen como se llamen.

    Salieron de una captura de una UHD 630 con todos los relojes en blanco.
    No era que no se leyeran: se buscaban en `card0/device/`, que es el enlace
    al dispositivo PCI, y i915 las publica en el nodo DRM. Encima han cambiado
    de sitio con el kernel 6.2, que las metió en `gt/gt0/` con prefijo `rps_`
    para poder tener varios motores gráficos por tarjeta.
    """

    def _uhd(self, **ficheros):
        self.tarjeta(0, ranura="0000:00:02.0", vendor="0x8086", device="0x9bc8")
        for nombre, valor in ficheros.items():
            _write(self.root / "card0" / nombre.replace("__", "/"), valor)
        return self.recolectar().freeze().gpus[0]

    def test_el_sitio_clasico_de_i915(self):
        gpu = self._uhd(gt_act_freq_mhz="350", gt_max_freq_mhz="1150")
        self.assertEqual(gpu.clocks.core_hz, 350_000_000)
        self.assertEqual(gpu.clocks.core_max_hz, 1_150_000_000)

    def test_el_sitio_nuevo_desde_el_kernel_6_2(self):
        gpu = self._uhd(**{"gt__gt0__rps_act_freq_mhz": "450",
                           "gt__gt0__rps_max_freq_mhz": "1200"})
        self.assertEqual(gpu.clocks.core_hz, 450_000_000)
        self.assertEqual(gpu.clocks.core_max_hz, 1_200_000_000)

    def test_prefiere_la_que_va_de_verdad_a_la_que_se_pide(self):
        """`act` es lo que hace el chip; `cur` es lo que se le ha pedido."""
        gpu = self._uhd(**{"gt__gt0__rps_act_freq_mhz": "300",
                           "gt__gt0__rps_cur_freq_mhz": "1100"})
        self.assertEqual(gpu.clocks.core_hz, 300_000_000)

    def test_si_solo_esta_la_pedida_vale_esa(self):
        gpu = self._uhd(**{"gt__gt0__rps_cur_freq_mhz": "900"})
        self.assertEqual(gpu.clocks.core_hz, 900_000_000)

    def test_sin_ninguna_de_las_dos_no_se_inventa(self):
        gpu = self._uhd()
        self.assertIsNone(gpu.clocks.core_hz)
        self.assertIsNone(gpu.clocks.core_max_hz)

    def test_una_gpu_parada_a_cero_no_es_un_dato_ausente(self):
        """0 MHz es la respuesta de un motor gráfico en reposo profundo."""
        gpu = self._uhd(gt_act_freq_mhz="0", gt_max_freq_mhz="1150")
        self.assertEqual(gpu.clocks.core_max_hz, 1_150_000_000)


class TestMemoriaQueNoSeConoce(unittest.TestCase):
    """Un dato que falta se dice que falta.

    Cuando el driver no publica la memoria ocupada, el resumen devolvía el
    total y la página lo pintaba bajo el renglón «En uso»: una integrada de
    Intel declaraba tener sus 11,6 GB ocupados al completo.
    """

    def test_sin_lo_usado_no_se_inventa_el_total(self):
        memoria = GpuMemory(total_bytes=12_426_808_320)
        self.assertEqual(render.gpu_memory_summary(memoria), render.DASH)

    def test_con_los_dos_se_resume_como_siempre(self):
        memoria = GpuMemory(total_bytes=16 * 1024 ** 3, used_bytes=4 * 1024 ** 3)
        self.assertEqual(render.gpu_memory_summary(memoria), "4 GiB de 16 GiB   (25 %)")


class TestCentinelasDelEnlace(unittest.TestCase):
    """Un dispositivo que no cuelga de un bus PCIe publica los ficheros igual.

    La gráfica integrada dice ancho 0 y máximo 255 (0xFF): son centinelas de
    «no hay enlace» y «no se sabe», no anchos. Sin filtrarlos, declaraba un
    enlace de 255 carriles.
    """

    def test_los_anchos_validos_son_los_de_la_especificacion(self):
        from silux.providers.drm import PCIE_WIDTHS

        for carriles in (1, 2, 4, 8, 12, 16, 32):
            self.assertIn(carriles, PCIE_WIDTHS)

    def test_los_centinelas_no_lo_son(self):
        from silux.providers.drm import PCIE_WIDTHS

        for centinela in (0, 255, 3, 7, 100):
            self.assertNotIn(centinela, PCIE_WIDTHS)


class TestAvisoDeIntel(unittest.TestCase):
    def test_la_temperatura_se_dice_una_vez_y_aparte(self):
        # The one thing an Intel integrated card has no way to give. It is
        # said by its own note, with the package's when there is one
        # (tests/test_igpu_temperature.py), not again in each usage notice.
        from silux.providers.drm import INTEL_NOTICES

        # La tabla lleva claves, no frases: se traducen aquí, porque lo
        # que hay que vigilar es lo que acaba leyendo el usuario.
        for clave, (mensaje, pista, detalle) in INTEL_NOTICES.items():
            with self.subTest(clave=clave):
                self.assertNotIn("temperatura", _(mensaje))
                self.assertTrue(_(pista))

    def test_only_the_permissions_one_promises_the_usage(self):
        # The other two show when permissions are there already. And none
        # promises the power: an integrated GPU's is RAPL's, with RAPL's own
        # note, and where RAPL reads without permissions it's on screen.
        from silux.providers.drm import INTEL_NOTICES

        self.assertIn("uso", _(INTEL_NOTICES["root"][0]))
        for key, (message, hint, _detail) in INTEL_NOTICES.items():
            with self.subTest(key=key):
                self.assertNotIn("consumo", _(message))
                self.assertNotIn("consumo", _(hint))

    def test_ninguno_manda_al_usuario_a_tocar_el_kernel(self):
        """Bajar perf_event_paranoid afloja el cerrojo de toda la máquina.

        A 0 —que es el único valor que sirve, comprobado: con 1 el contador
        sigue denegado— cualquier proceso sin privilegios puede perfilar el
        equipo entero. Eso no se le pide a nadie para ver un porcentaje, y
        menos cuando el ayudante privilegiado ya lo lee sin tocar nada.
        """
        from silux.providers.drm import INTEL_NOTICES

        # En los dos idiomas: el aviso se escribe dos veces y basta con
        # que se cuele en uno.
        for idioma in ("es", "en"):
            i18n.set_language(idioma)
            for clave, textos in INTEL_NOTICES.items():
                for texto in textos:
                    with self.subTest(clave=clave, idioma=idioma):
                        self.assertNotIn("paranoid", _(texto))
                        self.assertNotIn("CAP_PERFMON", _(texto))
                        self.assertNotIn("sysctl", _(texto))
        i18n.set_language("es")

    def test_i915_y_xe_ya_no_van_por_la_tabla_estatica(self):
        # Su aviso depende de si el usuario ha elevado permisos, y eso cambia
        # a mitad de sesión. La tabla la lee un proveedor que corre una vez.
        from silux.providers.drm import BLIND_DRIVERS

        self.assertNotIn("i915", BLIND_DRIVERS)
        self.assertNotIn("xe", BLIND_DRIVERS)

    def test_los_drivers_que_sí_publican_no_llevan_aviso(self):
        from silux.providers.drm import BLIND_DRIVERS

        self.assertNotIn("amdgpu", BLIND_DRIVERS)


class TestDondeSePintanLosAvisos(unittest.TestCase):
    """Un aviso vale de poco si está lejos del hueco que explica.

    En una UHD 630 sin CAP_PERFMON las cuatro fichas de arriba —uso,
    temperatura, consumo y VRAM— salen todas a «—», y la explicación se
    pintaba al final de la página, detrás de todas las tarjetas. Para leerla
    había que bajar del todo, así que en la práctica no se leía: la queja fue
    «no sale ningún dato abajo».
    """

    def _pagina_con(self, gpus, notes):
        from PySide6.QtWidgets import QApplication
        from silux.model import CpuInfo, Snapshot
        from silux.settings import Preferences
        from silux.ui import theme
        from silux.ui.pages.graphics import GraphicsPage

        app = qt.app()
        pagina = GraphicsPage(theme.palette_for(app, "dark"), Preferences())
        pagina.apply(Snapshot(monotonic_ns=0, cpu=CpuInfo(),
                              gpus=tuple(gpus), notes=tuple(notes)))
        return pagina

    def _cuantos_avisos(self, layout) -> int:
        return sum(1 for i in range(layout.count())
                   if layout.itemAt(i).widget() is not None)

    def test_el_aviso_de_una_grafica_va_en_su_tarjeta(self):
        nota = Note("gpus.0.utilization", Need.DRIVER, "Falta un driver.")
        pagina = self._pagina_con([Gpu(name="UHD 630")], [nota])
        self.assertEqual(self._cuantos_avisos(pagina._sections[0]._notices_host), 1)
        self.assertEqual(self._cuantos_avisos(pagina._notices_host), 0)

    def test_cada_grafica_recibe_el_suyo_y_no_el_de_al_lado(self):
        notas = [Note("gpus.1.utilization", Need.DRIVER, "Falta un driver.")]
        pagina = self._pagina_con(
            [Gpu(name="UHD 630"), Gpu(name="Radeon RX 9070 XT")], notas)
        self.assertEqual(self._cuantos_avisos(pagina._sections[0]._notices_host), 0)
        self.assertEqual(self._cuantos_avisos(pagina._sections[1]._notices_host), 1)

    def test_one_about_no_card_goes_under_the_first_cards_header(self):
        # Not above the card's name (the author's decision):
        # with the first card's notices, under its header.
        notes = [Note("gpus", Need.DRIVER, "No se encontró ninguna gráfica.")]
        page = self._pagina_con([Gpu(name="UHD 630")], notes)
        self.assertEqual(self._cuantos_avisos(page._sections[0]._notices_host), 1)
        self.assertEqual(self._cuantos_avisos(page._notices_host), 0)

    def test_one_with_a_number_that_doesnt_exist_isnt_lost_either(self):
        # If the provider numbers more cards than the page built, the notice
        # goes with the first card's instead of vanishing.
        notes = [Note("gpus.7.utilization", Need.DRIVER, "Falta un driver.")]
        page = self._pagina_con([Gpu(name="UHD 630")], notes)
        self.assertEqual(self._cuantos_avisos(page._sections[0]._notices_host), 1)

    def test_nvml_missing_goes_with_the_nvidia_card(self):
        # A laptop with Optimus (i5-12450h: a UHD and an RTX on NVIDIA's
        # driver), the RTX asleep, as it is most of the time: the UHD draws
        # the screen and comes first. The note that NVML is missing is the
        # GeForce's, not the UHD's.
        import dataclasses

        from tests.test_equipos import EQUIPOS, shared_snapshot

        gpus = shared_snapshot(EQUIPOS / "i5-12450h").gpus
        nvidia = next(i for i, g in enumerate(gpus) if g.driver == "nvidia")
        gpus = tuple(dataclasses.replace(g, suspended=True) if i == nvidia else g
                     for i, g in enumerate(gpus))
        note = Note("gpus.packages.nvml", Need.PACKAGE, "Falta NVML.")
        page = self._pagina_con(gpus, [note])
        self.assertEqual(self._cuantos_avisos(page._sections[nvidia]._notices_host), 1)
        for index, section in enumerate(page._sections[:len(gpus)]):
            if index != nvidia:
                self.assertEqual(self._cuantos_avisos(section._notices_host), 0)

    def test_without_any_card_it_stays_at_the_top(self):
        notes = [Note("gpus", Need.DRIVER, "No se encontró ninguna gráfica.")]
        page = self._pagina_con([], notes)
        self.assertEqual(self._cuantos_avisos(page._notices_host), 1)


class ClienteFalso:
    """Un ayudante de mentira que devuelve los contadores que se le digan."""

    def __init__(self, respuestas, conectado=True):
        self._respuestas = list(respuestas)
        self._conectado = conectado
        self.llamadas = 0

    def connected(self):
        return self._conectado

    def gpu_pmu(self):
        self.llamadas += 1
        siguiente = self._respuestas.pop(0)
        if isinstance(siguiente, Exception):
            raise siguiente
        return siguiente


def _lectura(reloj_ns, ocupado_ns, energia=None):
    motores = {"i915": {"rcs0-busy": ocupado_ns}}
    escalas = {}
    if energia is not None:
        motores["power"] = {"energy-gpu": energia}
        escalas["power"] = {"energy-gpu": 2.3283064365386963e-10}
    return reloj_ns, motores, escalas


class TestContadoresDelKernel(unittest.TestCase):
    """El uso y el consumo de una Intel, que solo salen del PMU de perf.

    Contrastado contra intel_gpu_top en una UHD 630 con glxgears delante:
    la herramienta de referencia daba 40-43 % y 2.07-2.35 W, y esta cuenta
    sobre los mismos contadores dio 42 % y 2.25 W.
    """

    def _proveedor(self, respuestas, conectado=True):
        from silux.providers.drm import GpuState

        cliente = ClienteFalso(respuestas, conectado)
        return GpuState(client=cliente), cliente

    def test_la_primera_lectura_solo_fija_la_referencia(self):
        proveedor, _ = self._proveedor([_lectura(0, 0)])
        self.assertEqual(proveedor._counters(1.0), (None, None))

    def test_la_segunda_ya_da_el_porcentaje(self):
        # Medio segundo ocupado dentro de una ventana de un segundo.
        proveedor, _ = self._proveedor([
            _lectura(1_000_000_000, 0),
            _lectura(2_000_000_000, 500_000_000),
        ])
        proveedor._counters(1.0)
        ocupacion, _ = proveedor._counters(1.0)
        self.assertAlmostEqual(ocupacion["i915"]["rcs0-busy"], 50.0)

    def test_un_contador_reiniciado_se_salta_esa_vuelta(self):
        proveedor, _ = self._proveedor([
            _lectura(1_000_000_000, 900_000_000),
            _lectura(2_000_000_000, 10_000_000),
        ])
        proveedor._counters(1.0)
        ocupacion, _ = proveedor._counters(1.0)
        self.assertEqual(ocupacion, {})

    def test_no_se_pasa_del_cien_por_cien(self):
        # En ventanas cortas el contador y el reloj no arrancan alineados.
        proveedor, _ = self._proveedor([
            _lectura(1_000_000_000, 0),
            _lectura(2_000_000_000, 1_000_100_000),
        ])
        proveedor._counters(1.0)
        ocupacion, _ = proveedor._counters(1.0)
        self.assertEqual(ocupacion["i915"]["rcs0-busy"], 100.0)

    def test_los_vatios_salen_del_contador_de_energia(self):
        # 2^32 unidades de 2^-32 julios son un julio; en un segundo, un vatio.
        proveedor, _ = self._proveedor([
            _lectura(1_000_000_000, 0, energia=0),
            _lectura(2_000_000_000, 0, energia=2**32),
        ])
        proveedor._counters(1.0)
        _, vatios = proveedor._counters(1.0)
        self.assertAlmostEqual(vatios, 1.0, places=6)

    def test_la_energia_no_se_cuela_como_un_motor_mas(self):
        proveedor, _ = self._proveedor([
            _lectura(1_000_000_000, 0, energia=0),
            _lectura(2_000_000_000, 0, energia=2**32),
        ])
        proveedor._counters(1.0)
        ocupacion, _ = proveedor._counters(1.0)
        self.assertNotIn("power", ocupacion)

    def test_sin_permisos_no_se_le_pregunta_nada(self):
        proveedor, cliente = self._proveedor([], conectado=False)
        self.assertEqual(proveedor._counters(1.0), (None, None))
        self.assertEqual(cliente.llamadas, 0)

    def test_una_maquina_sin_contadores_deja_de_preguntarse(self):
        from silux.privileged.client import PmuUnsupported

        proveedor, cliente = self._proveedor([PmuUnsupported("no hay")])
        proveedor._counters(1.0)
        proveedor._counters(1.0)
        proveedor._counters(1.0)
        self.assertEqual(cliente.llamadas, 1)

    def test_un_fallo_suelto_no_lo_da_por_perdido(self):
        # La tubería se puede cortar y el usuario volver a autorizar.
        from silux.privileged.client import HelperError

        proveedor, cliente = self._proveedor([
            HelperError("se cortó"),
            _lectura(1_000_000_000, 0),
            _lectura(2_000_000_000, 250_000_000),
        ])
        proveedor._counters(1.0)
        proveedor._counters(1.0)
        ocupacion, _ = proveedor._counters(1.0)
        self.assertAlmostEqual(ocupacion["i915"]["rcs0-busy"], 25.0)
        self.assertEqual(cliente.llamadas, 3)

    def test_sin_cliente_no_revienta(self):
        from silux.providers.drm import GpuState

        self.assertEqual(GpuState()._counters(1.0), (None, None))


class TestRepartoDeMotores(unittest.TestCase):
    def test_el_pmu_de_i915_tiene_nombre_fijo(self):
        from silux.providers.drm import _pmu_of

        self.assertEqual(_pmu_of({"driver": "i915"}), "i915")

    def test_el_de_xe_lleva_la_ranura_pci_detras(self):
        from silux.providers.drm import _pmu_of

        self.assertEqual(_pmu_of({"driver": "xe", "pci_slot": "0000:03:00.0"}),
                         "xe_0000_03_00.0")

    def test_las_demas_no_tienen(self):
        from silux.providers.drm import _pmu_of

        for gpu in ({"driver": "amdgpu"}, {"driver": "nvidia"},
                    {"driver": "xe"}, {}):
            with self.subTest(gpu=gpu):
                self.assertIsNone(_pmu_of(gpu))

    def test_el_render_y_el_video_van_a_campos_distintos(self):
        from silux.providers.drm import _intel_usage

        gpu = {"driver": "i915"}
        _intel_usage(gpu, {"i915": {"rcs0-busy": 40.0, "vcs0-busy": 12.0,
                                  "vecs0-busy": 3.0}})
        self.assertEqual(gpu["busy_percent"], 40.0)
        self.assertEqual(gpu["video_busy_percent"], 12.0)

    def test_con_varios_motores_manda_el_mayor_y_no_la_suma(self):
        # Sumar pasaría del 100 % sin que la tarjeta esté a tope de nada.
        from silux.providers.drm import _intel_usage

        gpu = {"driver": "i915"}
        _intel_usage(gpu, {"i915": {"rcs0-busy": 60.0, "ccs0-busy": 70.0}})
        self.assertEqual(gpu["busy_percent"], 70.0)

    def test_sin_contadores_no_se_inventa_un_cero(self):
        from silux.providers.drm import _intel_usage

        gpu = {"driver": "i915"}
        _intel_usage(gpu, None)
        self.assertNotIn("busy_percent", gpu)


class TestMotoresDeLaTarjeta(unittest.TestCase):
    """Una gráfica no es un bloque «al 40 %»: son varias unidades.

    Saber cuál va cargada distingue «la tarjeta no da más» de «solo está
    saturado el decodificador de video», que son dos problemas distintos con
    dos soluciones distintas.
    """

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.raiz = pathlib.Path(self._tmp.name)
        self.addCleanup(self._tmp.cleanup)

    def _motor(self, nombre, capacidades=""):
        carpeta = self.raiz / "engine" / nombre
        carpeta.mkdir(parents=True)
        (carpeta / "capabilities").write_text(capacidades + "\n", encoding="utf-8")

    def test_cada_motor_sale_con_su_funcion(self):
        from silux.providers.drm import _intel_engines

        for nombre in ("rcs0", "bcs0", "vcs0", "vecs0"):
            self._motor(nombre)
        # El modelo guarda la clave; el nombre de la función lo pone la
        # interfaz al pintarla, para que salga en el idioma de quien mira.
        funciones = {m.name: _(m.kind) for m in _intel_engines(self.raiz)}
        self.assertEqual(funciones, {"rcs0": "render", "bcs0": "copia",
                                     "vcs0": "vídeo",
                                     "vecs0": "mejora de vídeo"})

    def test_las_capacidades_no_salen_por_ningun_otro_sitio(self):
        # «hevc» dice que decodifica H.265 por hardware y «sfc» que trae
        # escalador. Ni Vulkan ni OpenGL lo cuentan.
        from silux.providers.drm import _intel_engines

        self._motor("vcs0", "hevc sfc")
        motor = _intel_engines(self.raiz)[0]
        self.assertEqual(motor.capabilities, ("hevc", "sfc"))

    def test_un_motor_desconocido_no_se_inventa_una_funcion(self):
        from silux.providers.drm import _intel_engines

        self._motor("zzz0")
        self.assertIsNone(_intel_engines(self.raiz)[0].kind)

    def test_sin_carpeta_de_motores_no_hay_motores(self):
        from silux.providers.drm import _intel_engines

        self.assertEqual(_intel_engines(self.raiz), ())

    def test_el_uso_del_pmu_se_pega_a_cada_motor(self):
        from silux.model import GpuEngine
        from silux.providers.drm import _intel_usage

        gpu = {"driver": "i915",
               "engines": (GpuEngine(name="rcs0", kind="render"),
                           GpuEngine(name="vcs0", kind="video"))}
        _intel_usage(gpu, {"i915": {"rcs0-busy": 42.0, "vcs0-busy": 0.0}})
        self.assertEqual([m.busy_percent for m in gpu["engines"]], [42.0, 0.0])

    def test_un_motor_parado_marca_cero_y_no_un_hueco(self):
        # Un motor a 0 % no es un dato ausente: es la respuesta.
        from silux.model import GpuEngine
        from silux.providers.drm import _intel_usage

        gpu = {"driver": "i915", "engines": (GpuEngine(name="bcs0"),)}
        _intel_usage(gpu, {"i915": {"bcs0-busy": 0.0}})
        self.assertEqual(gpu["engines"][0].busy_percent, 0.0)


class TestMotivosDeIntel(unittest.TestCase):
    """`gt/gt0/throttle_reason_*` de i915.

    Escrito con la documentación del kernel: la UHD 630 del volcado
    `i5-10400` no los publica. Los archivos son los que nombra `intel_gt_sysfs_pm.c`, uno por
    motivo con 0 o 1, y `throttle_reason_status` como resumen.
    """

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.raiz = pathlib.Path(self._tmp.name)
        (self.raiz / "gt" / "gt0").mkdir(parents=True)
        self.addCleanup(self._tmp.cleanup)

    def _motivos(self, **valores):
        for nombre, valor in valores.items():
            (self.raiz / "gt" / "gt0" / f"throttle_reason_{nombre}").write_text(f"{valor}\n")

    def test_sin_los_archivos_no_se_sabe(self):
        from silux.providers.drm import _intel_throttle

        self.assertEqual(_intel_throttle(self.raiz), (None, ()))

    def test_sin_frenar(self):
        from silux.providers.drm import _intel_throttle

        self._motivos(status=0, pl1=0, pl2=0, thermal=0)
        self.assertEqual(_intel_throttle(self.raiz), (False, ()))

    def test_frenando_por_dos_motivos(self):
        from silux.providers.drm import _intel_throttle

        self._motivos(status=1, pl1=1, pl2=0, thermal=1, prochot=0)
        self.assertEqual(_intel_throttle(self.raiz),
                         (True, ("gpu.throttle.intel.pl1", "gpu.throttle.intel.thermal")))


class TestReposoDeLaGrafica(unittest.TestCase):
    """El RC6, que sale de sysfs y no cuesta permisos.

    Es lo único de la telemetría de una Intel que se lee sin elevar nada, así
    que es lo que evita que la página esté del todo vacía antes de autorizar.
    """

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.raiz = pathlib.Path(self._tmp.name)
        (self.raiz / "gt" / "gt0").mkdir(parents=True)
        self.addCleanup(self._tmp.cleanup)

    def _dormido(self, ms):
        (self.raiz / "gt" / "gt0" / "rc6_residency_ms").write_text(f"{ms}\n")

    def test_la_primera_lectura_solo_fija_la_referencia(self):
        from silux.providers.drm import GpuState

        self._dormido(1000)
        self.assertIsNone(GpuState()._idle("card1", self.raiz, 1.0))

    def test_la_segunda_da_el_porcentaje(self):
        from silux.providers.drm import GpuState

        proveedor = GpuState()
        with mock.patch("silux.providers.drm.time.monotonic", side_effect=[10.0, 11.0]):
            self._dormido(1000)
            proveedor._idle("card1", self.raiz, 1.0)
            self._dormido(1800)          # 800 ms dormida en 1000 de ventana
            self.assertAlmostEqual(proveedor._idle("card1", self.raiz, 1.0), 80.0)

    def test_no_se_pasa_del_cien(self):
        from silux.providers.drm import GpuState

        proveedor = GpuState()
        with mock.patch("silux.providers.drm.time.monotonic", side_effect=[10.0, 11.0]):
            self._dormido(0)
            proveedor._idle("card1", self.raiz, 1.0)
            self._dormido(1200)
            self.assertEqual(proveedor._idle("card1", self.raiz, 1.0), 100.0)

    def test_un_contador_reiniciado_se_salta(self):
        from silux.providers.drm import GpuState

        proveedor = GpuState()
        self._dormido(5000)
        proveedor._idle("card1", self.raiz, 1.0)
        self._dormido(10)
        self.assertIsNone(proveedor._idle("card1", self.raiz, 1.0))

    def test_sin_contador_no_se_inventa(self):
        from silux.providers.drm import GpuState

        self.assertIsNone(GpuState()._idle("card1", self.raiz, 1.0))

    def test_no_es_lo_contrario_del_uso(self):
        # Entre trabajar y dormir hay un término medio —encendida y sin
        # trabajo— que gasta y que no cuenta como reposo. Si esto se juntara,
        # el dato dejaría de significar nada.
        from silux.model import Gpu

        self.assertIn("sleep_percent", Gpu.__dataclass_fields__)
        self.assertIsNone(Gpu(name="x").sleep_percent)


class TestElBotonDePermisos(unittest.TestCase):
    """Sin botón aquí, había que ir a Memoria o Almacenamiento y volver.

    El uso y el consumo de una Intel piden permisos, pero la única forma de
    darlos estaba en otras dos páginas. Quien mira Gráficos leía «requiere
    permisos» sin nada que pulsar, y tenía que adivinar dónde estaba el botón.
    """

    def _pagina_con(self, notes, gpus=None):
        from PySide6.QtWidgets import QApplication
        from silux.model import CpuInfo, Snapshot
        from silux.settings import Preferences
        from silux.ui import theme
        from silux.ui.pages.graphics import GraphicsPage

        app = qt.app()
        pagina = GraphicsPage(theme.palette_for(app, "dark"), Preferences())
        pagina.apply(Snapshot(monotonic_ns=0, cpu=CpuInfo(),
                              gpus=tuple(gpus or [Gpu(name="UHD 630")]),
                              notes=tuple(notes)))
        return pagina

    def test_el_aviso_de_permisos_trae_su_boton(self):
        nota = Note("gpus.0", Need.ROOT, "Hace falta elevar.")
        self.assertEqual(len(self._pagina_con([nota]).elevation_buttons), 1)

    def test_los_demas_avisos_no(self):
        # Un botón que no arregla nada es peor que ninguno.
        for need in (Need.HARDWARE, Need.DRIVER, Need.PLATFORM, Need.DATABASE):
            with self.subTest(need=need):
                nota = Note("gpus.0", need, "No lo expone.")
                self.assertEqual(self._pagina_con([nota]).elevation_buttons, [])

    def test_pulsarlo_pide_los_permisos(self):
        nota = Note("gpus.0", Need.ROOT, "Hace falta elevar.")
        pagina = self._pagina_con([nota])
        recibido = []
        pagina.elevation_requested.connect(lambda: recibido.append(True))
        pagina.elevation_buttons[0].click()
        self.assertEqual(recibido, [True])

    def test_cuando_ya_hay_permisos_el_boton_desaparece(self):
        pagina = self._pagina_con([Note("gpus.0", Need.ROOT, "Hace falta elevar.")])
        self.assertEqual(len(pagina.elevation_buttons), 1)
        # La nota cambia sola en cuanto el contador contesta.
        pagina.apply(__import__("silux.model", fromlist=["Snapshot"]).Snapshot(
            monotonic_ns=1,
            cpu=__import__("silux.model", fromlist=["CpuInfo"]).CpuInfo(),
            gpus=(Gpu(name="UHD 630"),),
            notes=(Note("gpus.0", Need.HARDWARE, "No lo expone."),)))
        self.assertEqual(pagina.elevation_buttons, [])


class TestElColorDelAviso(unittest.TestCase):
    """Un hecho del hardware no es una avería, y no debe pintarse igual.

    Con la misma banda ámbar para todo, «esta gráfica no trae sensor de
    temperatura» —que no va a cambiar nunca— se lee como una alarma
    permanente, igual de urgente que algo que sí se puede arreglar.
    """

    def test_lo_que_se_arregla_va_en_azul(self):
        from silux.ui.widgets import NEED_TONES

        for need in (Need.ROOT, Need.DRIVER, Need.DATABASE):
            with self.subTest(need=need):
                self.assertEqual(NEED_TONES[need], "action")

    def test_lo_que_es_asi_y_ya_esta_va_en_gris(self):
        from silux.ui.widgets import NEED_TONES

        for need in (Need.HARDWARE, Need.PLATFORM):
            with self.subTest(need=need):
                self.assertEqual(NEED_TONES[need], "idle")

    def test_un_fallo_nuestro_se_nota(self):
        from silux.ui.widgets import NEED_TONES

        self.assertEqual(NEED_TONES[Need.ERROR], "bad")

    def test_el_tono_llega_al_widget(self):
        from PySide6.QtWidgets import QApplication
        from silux.ui.widgets import Notice

        qt.app()
        self.assertEqual(Notice("t", "b", tone="idle").property("tone"), "idle")
        self.assertEqual(Notice("t", "b").property("tone"), "warn")

    def test_la_hoja_de_estilo_define_los_tres(self):
        from PySide6.QtWidgets import QApplication
        from silux.ui import theme

        app = qt.app()
        hoja = theme.stylesheet(theme.palette_for(app, "dark"))
        self.assertIn('QFrame#Notice[tone="idle"]', hoja)
        self.assertIn('QFrame#Notice[tone="bad"]', hoja)


class TestCodecsDeVideo(unittest.TestCase):
    """Lo que decide si un video se ve gastando dos vatios o quemando la CPU.

    Contrastado contra `vainfo` en una UHD 630: HEVC hasta 10 bits en los dos
    sentidos, H.264 en los dos, VP9 solo de lectura y ningún AV1, que esta
    generación no lo trae.
    """

    def _codecs(self, perfiles):
        """Monta la respuesta de VA-API a mano y la agrupa como el módulo."""
        from silux import gpuapi

        lib = mock.Mock()
        lib.vaMaxNumProfiles.return_value = len(perfiles)
        lib.vaMaxNumEntrypoints.return_value = 8
        lib.vaQueryConfigProfiles.side_effect = self._perfiles(perfiles)
        lib.vaQueryConfigEntrypoints.side_effect = self._entradas(perfiles)
        return gpuapi._va_codecs(lib, 1)

    @staticmethod
    def _perfiles(perfiles):
        def relleno(display, lista, cuantos):
            for i, (perfil, _entrypoints) in enumerate(perfiles):
                lista[i] = perfil
            cuantos._obj.value = len(perfiles)
            return 0
        return relleno

    @staticmethod
    def _entradas(perfiles):
        def relleno(display, perfil, lista, cuantos):
            puntos = dict(perfiles)[perfil]
            for i, punto in enumerate(puntos):
                lista[i] = punto
            cuantos._obj.value = len(puntos)
            return 0
        return relleno

    def test_decodificar_y_codificar_no_son_lo_mismo(self):
        # 7 = H.264 High; 1 = VLD (decodifica), 6 = EncSlice (codifica).
        solo_lee = self._codecs([(7, [1])])
        self.assertTrue(solo_lee[0]["decode"])
        self.assertFalse(solo_lee[0]["encode"])
        los_dos = self._codecs([(7, [1, 6])])
        self.assertTrue(los_dos[0]["encode"])

    def test_los_perfiles_de_un_mismo_codec_se_juntan(self):
        # 17 = HEVC Main y 18 = HEVC Main 10: un solo códec, no dos.
        codecs = self._codecs([(17, [1]), (18, [1, 6])])
        self.assertEqual(len(codecs), 1)
        self.assertEqual(codecs[0]["name"], "HEVC")
        self.assertEqual(codecs[0]["profiles"], ["Main", "Main 10"])

    def test_la_profundidad_es_la_mayor_que_admita(self):
        codecs = self._codecs([(17, [1]), (18, [1])])
        self.assertEqual(codecs[0]["bits"], 10)

    def test_un_punto_de_entrada_que_no_es_ni_leer_ni_escribir_no_cuenta(self):
        # 10 = VideoProc, 12 = Stats: postproceso y estadísticas.
        self.assertEqual(self._codecs([(7, [10, 12])]), [])

    def test_un_perfil_que_no_esta_en_la_tabla_se_ignora(self):
        # Antes que inventarse un nombre, no enseñarlo.
        self.assertEqual(self._codecs([(999, [1])]), [])

    def test_se_ordenan_por_lo_que_la_gente_busca(self):
        from silux.gpuapi import VA_ORDER

        # 0 = MPEG-2 Simple, 32 = AV1 Profile 0, 7 = H.264 High.
        nombres = [c["name"] for c in self._codecs([(0, [1]), (32, [1]), (7, [1])])]
        self.assertEqual(nombres, ["AV1", "H.264", "MPEG-2"])
        self.assertLess(VA_ORDER.index("AV1"), VA_ORDER.index("JPEG"))

    def test_cada_familia_conocida_tiene_su_nombre(self):
        from silux.gpuapi import VA_PROFILES

        familias = {familia for familia, _, _ in VA_PROFILES.values()}
        for esperada in ("H.264", "HEVC", "AV1", "VP9", "VP8", "MPEG-2"):
            with self.subTest(codec=esperada):
                self.assertIn(esperada, familias)


class TestRepartoDeCodecs(unittest.TestCase):
    """VA-API se abre sobre un nodo concreto, así que no hay que adivinar.

    Es lo contrario de lo que pasa con OpenGL, que no dice de qué tarjeta
    habla y obligó a casar por el nombre del fabricante.
    """

    def test_cada_tarjeta_recibe_los_de_su_nodo(self):
        from silux.providers.gpu_apis import _codecs_of

        respuesta = [{"node": "renderD129",
                      "codecs": [{"name": "AV1", "decode": True, "encode": False,
                                  "bits": 10, "profiles": ["Profile 0"]}]}]
        with mock.patch("silux.providers.gpu_apis.amdgpu.render_node",
                        return_value="/dev/dri/renderD129"):
            codecs = _codecs_of({"pci_slot": "0000:03:00.0"}, respuesta)
        self.assertEqual(len(codecs), 1)
        self.assertEqual(codecs[0].name, "AV1")
        self.assertTrue(codecs[0].decode)
        self.assertFalse(codecs[0].encode)

    def test_los_de_otra_tarjeta_no_se_le_cuelgan(self):
        from silux.providers.gpu_apis import _codecs_of

        respuesta = [{"node": "renderD128", "codecs": [{"name": "AV1"}]}]
        with mock.patch("silux.providers.gpu_apis.amdgpu.render_node",
                        return_value="/dev/dri/renderD129"):
            self.assertEqual(_codecs_of({"pci_slot": "0000:03:00.0"}, respuesta), ())

    def test_sin_ranura_no_se_atribuye_nada(self):
        from silux.providers.gpu_apis import _codecs_of

        self.assertEqual(_codecs_of({}, [{"node": "renderD128"}]), ())


class TestAnchoDeLasColumnas(unittest.TestCase):
    """La columna se mide al montarla, cuando aún no hay nada que medir.

    «Uso» se quedaba con el ancho de su cabecera —tres letras— y enseñaba
    «12…» en vez de «12.4 %». El mismo fallo que ya tenía el árbol de
    sensores, y se arregla igual: al llegar un valor la columna se ensancha;
    nunca se encoge, o la tabla bailaría a cada muestreo.
    """

    def _tabla(self):
        from PySide6.QtWidgets import QApplication
        from silux.ui.widgets import Table

        qt.app()
        return Table(("Motor", "Uso"), numeric=(False, True))

    def test_la_columna_se_ensancha_con_el_valor(self):
        tabla = self._tabla()
        tabla.set_rows([("rcs0", "0 %")])
        estrecha = tabla._anchos[1]
        tabla.set_rows([("rcs0", "100.0 %")])
        self.assertGreater(tabla._anchos[1], estrecha)

    def test_pero_no_se_encoge_cuando_el_valor_baja(self):
        tabla = self._tabla()
        tabla.set_rows([("rcs0", "100.0 %")])
        ancha = tabla._anchos[1]
        tabla.set_rows([("rcs0", "0 %")])
        self.assertEqual(tabla._anchos[1], ancha)

    def test_un_valor_desmesurado_no_estira_la_tabla_sin_fin(self):
        tabla = self._tabla()
        tabla.set_rows([("rcs0", "x" * 4000)])
        self.assertLess(tabla._anchos[1], 1000)


class TestCuadrosDeLaGrafica(unittest.TestCase):
    """Las seis cifras vivas de arriba de la página de Gráficos."""

    def _seccion(self, gpu):
        from PySide6.QtWidgets import QApplication
        from silux.model import CpuInfo, Snapshot
        from silux.settings import Preferences
        from silux.ui import theme
        from silux.ui.pages.graphics import GraphicsPage

        app = qt.app()
        # La página se guarda en la prueba: sin una referencia viva, el
        # recolector se lleva los QLabel de dentro antes de mirarlos.
        self.pagina = GraphicsPage(theme.palette_for(app, "dark"), Preferences())
        self.pagina.apply(Snapshot(monotonic_ns=0, cpu=CpuInfo(), gpus=(gpu,)))
        return self.pagina._sections[0]

    def test_la_frecuencia_del_nucleo_sale_en_megahercios(self):
        seccion = self._seccion(Gpu(
            name="RX 9070 XT",
            clocks=GpuClocks(core_hz=2_609_000_000, core_max_hz=3_000_000_000),
        ))
        self.assertEqual(seccion.tile_clock.value.text(), "2609")

    def test_el_reloj_de_memoria_y_su_tasa_de_datos_no_son_lo_mismo(self):
        """Una GDDR6 a 1258 MHz mueve 20 Gbps: dieciséis transferencias por
        ciclo. En el detalle va el reloj como lo dan GPU-Z y TechPowerUp, la
        tasa entre ocho, el mismo que en Relojes."""
        seccion = self._seccion(Gpu(
            name="RX 9070 XT", vendor="AMD",
            memory=GpuMemory(kind="GDDR6"),
            clocks=GpuClocks(core_hz=2_609_000_000,
                             memory_hz=1_258_000_000,
                             memory_average_hz=2_517_000_000),
        ))
        self.assertIn("2516 MHz", seccion.tile_clock.detail.full_text())

    def test_el_bus_de_memoria_no_es_la_vram_ocupada(self):
        """Una tarjeta con la VRAM llena y el bus parado tiene datos cargados
        y no los está tocando: son dos preguntas distintas. Las dos se
        contestan en la tarjeta de la memoria, no en fichas aparte."""
        from silux.i18n import _

        seccion = self._seccion(Gpu(
            name="RX 9070 XT",
            memory_busy_percent=21.0,
            memory=GpuMemory(total_bytes=17_095_983_104,
                             used_bytes=15_000_000_000,
                             bandwidth_bytes=644_096_000_000),
        ))
        self.assertIn("21 %", seccion.now.text_of(_("gpu.now.bus")))
        self.assertIn("88 %", seccion.now.text_of(_("gpu.now.vram")))

    def test_the_controllers_activity_is_no_bandwidth(self):
        """The share of time the memory controller was busy, times the top
        bandwidth, gave «13 GB/s de 112 GB/s»: a figure nobody measured, at
        a clock the memory may not be running at."""
        from silux.i18n import _

        seccion = self._seccion(Gpu(
            name="RX 9070 XT", memory_busy_percent=21.0,
            memory=GpuMemory(bandwidth_bytes=644_096_000_000),
        ))
        text = seccion.now.text_of(_("gpu.now.bus"))
        self.assertIn("21 %", text)
        self.assertNotIn("GB/s", text)
        self.assertNotIn("644", text)

    def test_una_grafica_que_no_publica_nada_no_inventa_ceros(self):
        """Una Intel sin permisos deja los cuadros a «—», no a cero: no leer
        un dato no es que valga cero."""
        seccion = self._seccion(Gpu(name="UHD 630"))
        for nombre in ("tile_clock", "tile_temp"):
            with self.subTest(cuadro=nombre):
                cuadro = getattr(seccion, nombre)
                self.assertEqual(cuadro.value.text(), render.DASH)
                self.assertFalse(cuadro.detail.isVisible())


class TestGraficaSinDriver(unittest.TestCase):
    """Cuando el kernel se queda en el framebuffer de respaldo.

    Salió de la captura de un usuario: una ficha titulada «Gráfica 0» con
    driver `simple-framebuffer` y absolutamente todos los campos a un guion,
    que se lee como que el programa está roto. No lo estaba: ese driver es el
    respaldo que pone el kernel para tener imagen, no sabe nada del chip que
    hay debajo, y la ficha no tenía de dónde sacar ni el nombre.

    El bus PCI sí enumera la tarjeta aunque nadie sepa hablarle, y de ahí sale
    al menos quién es.
    """

    def test_el_framebuffer_generico_no_se_confunde_con_un_driver(self):
        from silux.providers.drm import GENERIC_FRAMEBUFFER

        for falso in ("simple-framebuffer", "simpledrm", "efifb", "vesafb"):
            self.assertIn(falso, GENERIC_FRAMEBUFFER)
        for real in ("amdgpu", "i915", "nouveau", "nvidia", "xe", "radeon"):
            self.assertNotIn(real, GENERIC_FRAMEBUFFER)

    # Un pci.ids recortado con lo justo. Preguntarle al del sistema hacía que
    # el test dependiera de la versión de hwdata que tuviera puesta quien lo
    # ejecuta: la 3050 Mobile es de 2021 y en una base anterior no está, así
    # que la prueba reventaba con un KeyError que no dice nada de la gráfica
    # ni del proveedor. Y donde no hay hwdata ninguna —el contenedor del CI—
    # no está ninguna. Lo que se comprueba aquí es que del bus salga un
    # nombre; de leer el fichero ya se ocupa test_pciids.
    PCI_IDS = """\
10de  NVIDIA Corporation
\t25a2  GA107M [GeForce RTX 3050 Mobile]
"""

    def test_una_grafica_del_bus_se_identifica_sin_driver(self):
        """El bus da vendor y device; `pciids` los convierte en un nombre."""
        from silux import pciids

        with tempfile.TemporaryDirectory() as carpeta:
            ruta = pathlib.Path(carpeta) / "pci.ids"
            ruta.write_text(self.PCI_IDS, encoding="utf-8")
            with mock.patch.object(pciids, "database_path", lambda: ruta):
                # Los de una RTX 3050 Mobile, de las que llegaron en capturas.
                nombres = pciids.lookup([(0x10DE, 0x25A2)])

        marca, modelo = nombres[(0x10DE, 0x25A2)]
        self.assertIn("NVIDIA", marca)
        self.assertIn("3050", modelo)

    def test_se_reconocen_las_dos_clases_pci_de_una_grafica(self):
        """La 3D controller es la dedicada de un portátil, sin salida propia."""
        from silux.providers.drm import GRAPHICS_CLASSES

        self.assertIn(0x030000, GRAPHICS_CLASSES)
        self.assertIn(0x030200, GRAPHICS_CLASSES)


class TestNucleosCudaDeNvidia(unittest.TestCase):
    """NVML no contesta lo mismo en todas las tarjetas.

    Dos capturas de dos usuarios, el mismo día: una GTX 1660 Ti diciendo
    «1536 núcleos CUDA», que son los suyos, y una RTX 4060 diciendo «24», que
    son sus multiprocesadores —lleva 3072—. La función es la misma en las dos,
    `nvmlDeviceGetNumGpuCores`, y lo que devuelve depende de la generación.
    """

    def test_lo_que_ya_son_nucleos_se_deja_como_esta(self):
        from silux.providers.nvidia import _cuda_cores

        self.assertEqual(_cuda_cores({"codename": "TU116"}, 1536), 1536)

    def test_los_multiprocesadores_se_convierten_a_nucleos(self):
        from silux.providers.nvidia import _cuda_cores

        # RTX 4060: 24 multiprocesadores de Ada, 128 núcleos cada uno.
        self.assertEqual(_cuda_cores({"codename": "AD107"}, 24), 3072)
        # RTX 3050 Mobile: 16 de Ampere.
        self.assertEqual(_cuda_cores({"codename": "GA107M"}, 16), 2048)

    def test_una_arquitectura_desconocida_no_se_inventa(self):
        """Antes que un número creíble y falso, ninguno."""
        from silux.providers.nvidia import _cuda_cores

        self.assertIsNone(_cuda_cores({"codename": "XX999"}, 24))
        self.assertIsNone(_cuda_cores({}, 24))

    def test_sin_dato_sigue_sin_haber_dato(self):
        from silux.providers.nvidia import _cuda_cores

        self.assertIsNone(_cuda_cores({"codename": "AD107"}, None))


class TestSalidasLibres(unittest.TestCase):
    """Los conectores sin nada enchufado no ocupan una fila cada uno.

    Un MacBook Air de 11 pulgadas enseñaba cuatro filas seguidas —DP-1, DP-2,
    HDMI-A-1, HDMI-A-2— con los seis campos a guiones, y solo la quinta, su
    propia pantalla, con datos. Cuatro quintas partes de la tabla eran salidas
    que el chip expone y esa carcasa no trae.
    """

    @classmethod
    def setUpClass(cls):
        from PySide6.QtWidgets import QApplication

        cls.app = qt.app()

    def _pagina(self, salidas):
        import dataclasses

        from silux.settings import Preferences
        from silux.ui import theme
        from silux.ui.pages.graphics import GraphicsPage

        theme.set_density("normal", "normal")
        foto = muestras.foto_real()
        if not foto.gpus:
            self.skipTest("esta máquina no tiene ninguna gráfica")
        gpu = dataclasses.replace(foto.gpus[0], displays=tuple(salidas))
        pagina = GraphicsPage(theme.palette_for(self.app, "dark"),
                              Preferences(font_scale="normal").normalized())
        pagina.apply(dataclasses.replace(foto, gpus=(gpu,)))
        return pagina

    @staticmethod
    def _linea_de_libres(pagina):
        """La etiqueta vive en la tarjeta de cada gráfica, no en la página."""
        from silux.ui.pages.graphics import GpuSection

        bloque = pagina.findChildren(GpuSection)[0]
        return bloque.displays_free

    def test_las_libres_se_juntan_en_una_linea(self):
        from silux.model import Display
        from silux.ui.widgets import Table

        pagina = self._pagina([
            Display(connector="DP-1", connected=False),
            Display(connector="DP-2", connected=False),
            Display(connector="HDMI-A-1", connected=False),
            Display(connector="eDP-1", connected=True, width=1366, height=768),
        ])
        tabla = pagina.findChildren(Table)[-1]
        self.assertEqual(len(tabla._cells), 1, "solo la conectada va en la tabla")
        self.assertEqual(tabla._cells[0][0].full_text(), "eDP-1")

        etiqueta = self._linea_de_libres(pagina)
        texto = etiqueta.text()
        for suelta in ("DP-1", "DP-2", "HDMI-A-1"):
            self.assertIn(suelta, texto)
        self.assertNotIn("eDP-1", texto)

    def test_sin_ninguna_libre_no_sobra_una_linea_vacia(self):
        from silux.model import Display

        pagina = self._pagina([Display(connector="DP-1", connected=True)])
        self.assertEqual(self._linea_de_libres(pagina).text(), "")


class TestLaIntegradaDeUnaApu(unittest.TestCase):
    """«HawkPoint2» es un nombre en clave, no el nombre de una gráfica.

    Lo trajo la captura de un usuario con un Ryzen 7 7445HS: su Radeon 740M
    salía titulada «HawkPoint2» y con el nombre en clave vacío. `pci.ids` llama
    así al 1002:1901, sin los corchetes donde suele poner el nombre comercial,
    y de ahí no se puede sacar otra cosa.

    Quien sí lo sabe es el procesador, que se llama «AMD Ryzen 7 7445HS w/
    Radeon 740M Graphics». El código que lo aprovecha estaba escrito desde
    hacía tiempo y no se ejecutó nunca: usaba `draft` sin recibirlo, o sea un
    NameError, y como la condición de delante corta cuando el nombre lleva
    «Radeon» dentro, en las máquinas con tarjeta dedicada no saltaba jamás.
    Solo reventaba en las APU, que son justo las que ese código venía a
    arreglar. No había test que recorriera ese camino; este es ese test.
    """

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.raiz = pathlib.Path(self._tmp.name)
        self.addCleanup(self._tmp.cleanup)

    def _dispositivo(self, vendor=0x1002, device=0x1901):
        """Un nodo PCI con lo justo para que `_identidad` lo lea."""
        for nombre, valor in (("vendor", vendor), ("device", device),
                              ("subsystem_vendor", 0x1043),
                              ("subsystem_device", 0x1504),
                              ("revision", 0xC1)):
            (self.raiz / nombre).write_text(f"0x{valor:04x}\n", encoding="utf-8")
        return self.raiz

    def _draft(self, marca):
        from silux.providers.base import Draft

        draft = Draft()
        draft.types["general"] = {"brand": marca}
        return draft

    def _con_pciids(self, nombre):
        """Fija lo que responde la base de datos de PCI.

        Sin esto el test depende de qué `pci.ids` tenga puesto quien lo
        ejecuta: el de Ubuntu 22.04 todavía no conoce el 1002:1901 y devuelve
        nada, así que el nombre en clave salía vacío y el test fallaba en el
        CI por lo mismo que este archivo está arreglando en otros sitios.
        """
        from unittest import mock

        from silux.providers import drm

        return mock.patch.object(drm.pciids, "lookup",
                                 return_value={(0x1002, 0x1901): ("AMD", nombre)})

    def test_el_nombre_comercial_sale_de_la_marca_del_procesador(self):
        from silux.providers.drm import DrmGpus

        gpu = {}
        draft = self._draft("AMD Ryzen 7 7445HS w/ Radeon 740M Graphics")
        with self._con_pciids("HawkPoint2"):
            DrmGpus._identity(gpu, self._dispositivo(), draft)

        self.assertEqual(gpu["name"], "Radeon 740M")
        self.assertEqual(gpu["codename"], "HawkPoint2")

    def test_una_dedicada_conserva_el_nombre_que_ya_tenia(self):
        """Si ya pone «Radeon» algo, ese nombre salió de pci.ids y es más
        concreto que el de la cadena del procesador.

        El caso de verdad: un portátil con integrada y tarjeta aparte, donde
        la marca del procesador nombra la suya y la dedicada no es esa.
        """
        from silux.providers.drm import DrmGpus

        gpu = {}
        draft = self._draft("AMD Ryzen 7 7445HS w/ Radeon 740M Graphics")
        with self._con_pciids("Radeon RX 7600M XT"):
            DrmGpus._identity(gpu, self._dispositivo(), draft)

        self.assertEqual(gpu["name"], "Radeon RX 7600M XT")

    def test_un_procesador_sin_integrada_no_inventa_ninguna(self):
        """Sin «w/ Radeon ... Graphics» en la marca no hay de dónde sacarlo,
        y el nombre en clave se queda como está en vez de rellenarse."""
        from silux.providers.drm import DrmGpus

        gpu = {}
        draft = self._draft("AMD Ryzen 7 5800X3D 8-Core Processor")
        with self._con_pciids("HawkPoint2"):
            DrmGpus._identity(gpu, self._dispositivo(), draft)

        self.assertEqual(gpu["name"], "HawkPoint2")

    def test_identidad_recibe_el_draft_que_necesita(self):
        """La firma es lo que faltaba, así que se vigila la firma.

        Con `draft` fuera de ella el fallo no es un dato mal puesto: es un
        NameError en mitad de la detección, y solo en los equipos que no
        están aquí.
        """
        import inspect

        from silux.providers.drm import DrmGpus

        parametros = inspect.signature(DrmGpus._identity).parameters
        self.assertIn("draft", parametros,
                      "_identidad usa draft; tiene que recibirlo")


class TestNoAplica(unittest.TestCase):
    """Lo que en una integrada no está vacío: es que no existe.

    La ficha de una Iris Xe salía con un dato de once en «Memoria de video» y
    dos de catorce en «Sensores». Un guion dice «no lo sé», y ahí era falso
    diez veces seguidas: no falta el tipo de memoria, es que no hay chip de
    memoria del que decirlo.
    """

    def _iris_xe(self, **cambios):
        base = dict(index=0, name="Iris Xe Graphics", vendor="Intel",
                    driver="i915", integrated=True,
                    memory=GpuMemory(gtt_total_bytes=11_500_000_000))
        base.update(cambios)
        return Gpu(**base)

    def test_una_integrada_sin_memoria_propia_esconde_lo_que_no_tiene(self):
        from silux.ui.pages.graphics import not_applicable

        ocultos, _pies = not_applicable(self._iris_xe())
        self.assertIn("gpu.vram.type", ocultos["memory"])
        self.assertIn("gpu.vram.bus", ocultos["memory"])
        self.assertIn("gpu.clock.memory", ocultos["clocks"])
        self.assertIn("gpu.sensor.fan", ocultos["sensors"])

    def test_pero_deja_lo_que_sí_es_suyo(self):
        from silux.ui.pages.graphics import not_applicable

        ocultos, _pies = not_applicable(self._iris_xe())
        # La memoria que toma del sistema es justo lo que sí tiene.
        self.assertNotIn("gpu.vram.shared", ocultos["memory"])
        self.assertNotIn("gpu.clock.core", ocultos["clocks"])
        self.assertNotIn("gpu.sensor.power", ocultos["sensors"])

    def test_an_apus_link_is_internal(self):
        """The Radeon 740M is integrated and publishes «PCIe 4.0 × 16»: the
        processor's own wiring, not a slot (test_built_in_gpu)."""
        from silux.ui.pages.graphics import not_applicable

        radeon = Gpu(index=0, name="Radeon 740M", vendor="AMD", driver="amdgpu",
                     integrated=True)
        ocultos, pies = not_applicable(radeon)
        self.assertIn("gpu.clock.link", ocultos["clocks"])
        self.assertIn("gpu.clock.linkmax", ocultos["clocks"])
        self.assertIn(_("gpu.na.apu.link"), pies["clocks"])

    def test_pero_la_de_intel_va_dentro_del_procesador_y_no_tiene_enlace(self):
        import dataclasses
        from silux.ui.pages.graphics import not_applicable

        iris = dataclasses.replace(self._iris_xe(), driver="i915")
        ocultos, pies = not_applicable(iris)
        self.assertIn("gpu.clock.link", ocultos["clocks"])
        self.assertIn("gpu.clock.linkmax", ocultos["clocks"])
        self.assertIn("PCIe", pies["clocks"])
        # Con el driver sin identificar no se afirma nada.
        ocultos, _pies = not_applicable(dataclasses.replace(iris, driver=None))
        self.assertNotIn("gpu.clock.link", ocultos["clocks"])

    def test_una_integrada_con_memoria_propia_conserva_su_ficha(self):
        """La 740M reserva 512 MB de DDR5 y los publica por el ioctl."""
        from silux.ui.pages.graphics import not_applicable

        radeon = Gpu(index=0, name="Radeon 740M", vendor="AMD", driver="amdgpu",
                     integrated=True,
                     memory=GpuMemory(total_bytes=512 * 1024**2, kind="DDR5",
                                      bus_bits=64))
        ocultos, _pies = not_applicable(radeon)
        # All but a Resizable BAR: the processor sees all of its memory.
        self.assertEqual(ocultos["memory"], {"gpu.vram.rebar"})
        self.assertFalse({"gpu.clock.memory", "gpu.clock.memmax"} & ocultos["clocks"])
        # Lo suyo sigue sin ser suyo: no tiene ventilador propio.
        self.assertIn("gpu.sensor.fan", ocultos["sensors"])

    def test_una_dedicada_no_esconde_nada(self):
        from silux.ui.pages.graphics import not_applicable

        rx = Gpu(index=0, name="Radeon RX 9070 XT", vendor="AMD", integrated=False,
                 memory=GpuMemory(total_bytes=16 * 1024**3))
        ocultos, pies = not_applicable(rx)
        self.assertEqual(ocultos, {"card": set(), "memory": set(), "clocks": set(),
                                   "sensors": set()})
        self.assertEqual(set(pies.values()), {""})

    def test_si_no_se_sabe_si_es_integrada_no_se_esconde_nada(self):
        """Con nouveau no se lee la VRAM y una GTX 1050 acababa de integrada.

        Quitarle la memoria a una dedicada sería peor que un guion de más.
        """
        from silux.ui.pages.graphics import not_applicable

        dudosa = Gpu(index=0, name="GeForce GTX 1050", integrated=None)
        ocultos, _pies = not_applicable(dudosa)
        self.assertEqual(ocultos["memory"], set())

    def test_lo_escondido_se_dice_al_pie(self):
        """Nada desaparece en silencio: si a alguien le falta un campo que su
        tarjeta sí tiene, lo lee ahí y lo puede reportar."""
        from silux.ui.pages.graphics import not_applicable

        _ocultos, pies = not_applicable(self._iris_xe())
        self.assertIn("memoria propia", pies["memory"])
        self.assertTrue(pies["sensors"])


class TestNoAplicaEnPantalla(unittest.TestCase):
    """Que las filas se escondan de verdad, no solo en la tabla de reglas."""

    @classmethod
    def setUpClass(cls):
        from PySide6.QtWidgets import QApplication

        cls.app = qt.app()

    def _seccion(self, gpu):
        from silux.settings import Preferences
        from silux.ui import theme
        from silux.ui.pages.graphics import GpuSection

        theme.set_density("normal", "normal")
        seccion = GpuSection(theme.palette_for(self.app, "dark"),
                             Preferences(font_scale="normal").normalized())
        seccion.apply(gpu)
        return seccion

    # Se mira `isHidden` y no `isVisible`: un widget cuya ventana no se ha
    # mostrado nunca es invisible aunque nadie lo haya escondido, así que
    # `isVisible` daría falso para todo y el test pasaría sin comprobar nada.
    # `isHidden` dice si se le llamó a `setVisible(False)`, que es la causa.
    def test_the_bus_row_goes_on_an_iris_xe(self):
        section = self._seccion(Gpu(
            index=0, name="Iris Xe Graphics", vendor="Intel", driver="i915",
            integrated=True, memory=GpuMemory(gtt_total_bytes=11_500_000_000)))
        self.assertTrue(section.memory._values[_("gpu.vram.bus")].isHidden())
        # And the one that is its own stays.
        self.assertFalse(section.memory._values[_("gpu.vram.shared")].isHidden())
        # The why, on its card's title, not under it.
        from silux.ui.widgets import Card
        card = section.memory.parentWidget()
        while not isinstance(card, Card):
            card = card.parentWidget()
        self.assertIn(_("gpu.na.novram"), card._title_label.toolTip())
        self.assertFalse(section.memory_pie.text())

    def test_y_vuelve_si_el_sitio_lo_ocupa_una_dedicada(self):
        """Las secciones se reutilizan entre muestreos, no se recrean."""
        seccion = self._seccion(Gpu(
            index=0, name="Iris Xe Graphics", vendor="Intel", driver="i915",
            integrated=True, memory=GpuMemory(gtt_total_bytes=11_500_000_000)))
        seccion.apply(Gpu(index=0, name="Radeon RX 9070 XT", vendor="AMD",
                          integrated=False,
                          memory=GpuMemory(total_bytes=16 * 1024**3, bus_bits=256)))
        self.assertFalse(seccion.memory._values[_("gpu.vram.bus")].isHidden())
        # The integrated's sentence goes; what this one doesn't give is said.
        self.assertNotIn(_("gpu.na.novram"), seccion.memory_pie.text())


class TestTheLinkOfACardWithItsOwnSwitch(BancoDrm):
    """An Arc's link is its switch's upstream port's, never «PCIe 1.0 × 1».

    The GPU and its switch's inner downstream port publish 2.5 GT/s × 1 on
    every Arc A and B (Intel, article 000094587). An A770 behind an AMD root
    port (ryzen7-5800x-arc-a770) read 16 GT/s × 16 at the switch's upstream
    port, as the root port did. The two inner hops are left out, and the
    rest counts as for any card: the slowest hop.

    Each chain goes from the root port to the GPU: (address, GT/s, lanes,
    vendor). The vendors are what tells the card's switch from the board's.
    """

    INTEL, AMD = "0x8086", "0x1002"

    def _link_of(self, chain, gpu_vendor=INTEL, device="0x56a0", gpu_link=True):
        """`gpu_link`: False for a GPU that publishes no link files of its
        own, as the dumped A770 on i915."""
        destino = self.cadena_pcie(1, [(a, s, w) for a, s, w, _v in chain])
        if not gpu_link:
            for name in ("max_link_speed", "max_link_width",
                         "current_link_speed", "current_link_width"):
                (destino / name).unlink(missing_ok=True)
        ruta = self.root / "pci0000:00"
        for direccion, _s, _w, vendor in chain:
            ruta = ruta / direccion
            _write(ruta / "vendor", vendor)
        _write(destino / "vendor", gpu_vendor)
        _write(destino / "device", device)
        _write(destino / "class", "0x030000")
        (self.root / "card1" / "device").symlink_to(destino)
        driver = "i915" if gpu_vendor == self.INTEL else "amdgpu"
        (self.root / driver).mkdir()
        (destino / "driver").symlink_to(self.root / driver)
        return render.pcie_link(self.recolectar().freeze().gpus[0].link)

    def test_an_arc_on_an_intel_processor_s_root_port(self):
        self.assertEqual(self._link_of([
            ("0000:00:01.0", "16.0", 16, self.INTEL),   # the processor's root port
            ("0000:01:00.0", "16.0", 16, self.INTEL),   # the card's switch, upstream
            ("0000:02:01.0", "2.5", 1, self.INTEL),     # the card's switch, downstream
            ("0000:03:00.0", "2.5", 1, self.INTEL),     # the GPU
        ]), "PCIe 4.0 × 16")

    def test_an_arc_that_publishes_no_link_of_its_own(self):
        # The dumped A770 on i915: only its switch's inner port says
        # 2.5 GT/s × 1. Read on the GPU alone, it was taken for no switch,
        # and that port's link was shown: «PCIe 1.0 × 1».
        self.assertEqual(self._link_of([
            ("0000:00:03.1", "16.0", 16, self.AMD),     # the AMD root port
            ("0000:08:00.0", "16.0", 16, self.INTEL),   # the card's switch, upstream
            ("0000:09:01.0", "2.5", 1, self.INTEL),     # the card's switch, downstream
            ("0000:0a:00.0", "2.5", 1, self.INTEL),     # the GPU, without its files
        ], gpu_link=False), "PCIe 4.0 × 16")

    def test_an_arc_on_an_amd_chipset_s_slot(self):
        self.assertEqual(self._link_of([
            ("0000:00:01.2", "16.0", 4, self.AMD),      # root port to the chipset
            ("0000:01:00.0", "16.0", 4, self.AMD),      # the chipset's upstream port
            ("0000:02:08.0", "16.0", 4, self.AMD),      # the chipset's slot
            ("0000:03:00.0", "16.0", 4, self.INTEL),    # the card's switch, upstream
            ("0000:04:01.0", "2.5", 1, self.INTEL),
            ("0000:05:00.0", "2.5", 1, self.INTEL),
        ]), "PCIe 4.0 × 4")

    def test_an_arc_in_a_thunderbolt_enclosure(self):
        self.assertEqual(self._link_of([
            ("0000:00:07.0", "8.0", 4, self.INTEL),     # Thunderbolt's root port
            ("0000:01:00.0", "8.0", 4, self.INTEL),     # the enclosure's controller
            ("0000:02:01.0", "8.0", 4, self.INTEL),
            ("0000:03:00.0", "8.0", 16, self.INTEL),    # the card's switch, upstream
            ("0000:04:01.0", "2.5", 1, self.INTEL),
            ("0000:05:00.0", "2.5", 1, self.INTEL),
        ]), "PCIe 3.0 × 4")

    def test_an_intel_gpu_straight_on_a_root_port_keeps_its_own_link(self):
        self.assertEqual(self._link_of([
            ("0000:00:01.0", "8.0", 8, self.INTEL),
            ("0000:01:00.0", "8.0", 8, self.INTEL),     # the GPU, no switch
        ]), "PCIe 3.0 × 8")

    def test_a_radeon_with_its_switch_as_before(self):
        self.assertEqual(self._link_of([
            ("0000:00:01.1", "16.0", 16, self.AMD),
            ("0000:01:00.0", "32.0", 16, self.AMD),     # its switch reads 32 inside
            ("0000:02:00.0", "32.0", 16, self.AMD),
            ("0000:03:00.0", "32.0", 16, self.AMD),
        ], gpu_vendor=self.AMD, device="0x7550"), "PCIe 4.0 × 16")

    def test_the_integrated_gpu_has_no_switch(self):
        dispositivo = self.tarjeta(0, ranura="0000:00:02.0", vendor="0x8086",
                                   device="0x9bc8", **{"class": "0x030000"})
        self.assertEqual(drm._card_switch_hops(dispositivo), 0)

    def test_an_arc_passed_to_a_virtual_machine_has_no_link_to_read(self):
        # Under q35's emulated root port (1b36:000c), with its switch out of
        # sight: VFIO passes the GPU's own 2.5 GT/s × 1 through, which is not
        # its link.
        self.assertEqual(self._link_of([
            ("0000:00:1c.0", "16.0", 32, "0x1b36"),
            ("0000:01:00.0", "2.5", 1, self.INTEL),     # the GPU
        ]), render.DASH)

    def test_an_arc_on_an_emulated_intel_root_port_neither(self):
        # libvirt's ioh3420 is an Intel root port (8086:3420).
        self.assertEqual(self._link_of([
            ("0000:00:1c.0", "2.5", 1, self.INTEL),
            ("0000:01:00.0", "2.5", 1, self.INTEL),
        ]), render.DASH)

    def test_an_intel_card_with_a_real_link_keeps_it_behind_an_enclosure(self):
        # A DG1 has no switch: under a Thunderbolt enclosure's port it was
        # taken for an Arc, and its link with the port left out.
        self.assertEqual(self._link_of([
            ("0000:00:01.0", "16.0", 16, self.INTEL),
            ("0000:01:00.0", "16.0", 16, self.INTEL),   # the enclosure, upstream
            ("0000:02:01.0", "8.0", 4, self.INTEL),     # the enclosure, downstream
            ("0000:03:00.0", "16.0", 8, self.INTEL),    # the DG1
        ], device="0x4905"), "PCIe 3.0 × 4")

    def test_the_dumped_a770_on_its_pages(self):
        from tests.screens import section
        graphics = section("ryzen7-5800x-arc-a770", "Gráficos")
        self.assertIn("PCIe 4.0 × 16", graphics)
        board = section("ryzen7-5800x-arc-a770", "Placa base")
        arc = next(line for line in board.splitlines() if "| Arc A770 |" in line)
        self.assertIn("PCIe 4.0 × 16", arc)
        self.assertNotIn(_("board.pci.onboard"), arc)


class TestLasArc(BancoDrm):
    """Una Arc no enseña lo de la integrada ni niega lo que sí publica.

    - i915_pmu.c: el PMU se llama «i915» solo en la integrada (`is_igp`:
      0000:00:02.0); cualquier otra, «i915_» con su dev_name y los dos puntos
      cambiados por guiones bajos.
    - xe_hwmon.c: la temperatura de una dedicada va en el canal del paquete,
      etiquetado «pkg», y la de la memoria en «vram». i915 y xe solo
      registran hwmon en las dedicadas.
    """

    def arc(self, driver: str, etiquetas=()):
        dispositivo = self.tarjeta(1, ranura="0000:03:00.0", vendor="0x8086",
                                   device="0xe20b", **{"class": "0x030000"})
        (self.root / driver).mkdir(exist_ok=True)
        (dispositivo / "driver").symlink_to(self.root / driver)
        for nombre, valor in etiquetas:
            _write(dispositivo / "hwmon" / "hwmon6" / nombre, valor)
        return dispositivo

    def test_el_pmu_de_una_arc_con_i915_es_el_suyo(self):
        from silux.providers.drm import _pmu_of
        self.assertEqual(_pmu_of({"driver": "i915", "pci_slot": "0000:03:00.0"}),
                         "i915_0000_03_00.0")
        self.assertEqual(_pmu_of({"driver": "i915", "pci_slot": "0000:00:02.0"}), "i915")

    def test_no_se_lleva_el_uso_de_la_integrada(self):
        from silux.providers.drm import _intel_usage
        arc = {"driver": "i915", "pci_slot": "0000:03:00.0"}
        _intel_usage(arc, {"i915": {"rcs0-busy": 37.0}})
        self.assertIsNone(arc.get("busy_percent"))

    def test_la_temperatura_de_xe_va_en_pkg(self):
        self.arc("xe", (("temp2_label", "pkg"), ("temp2_input", "52000"),
                        ("temp3_label", "vram"), ("temp3_input", "60000")))
        draft = self.recolectar()
        gpu = draft.freeze().gpus[0]
        self.assertEqual(gpu.temp_c, 52.0)
        self.assertEqual(gpu.temp_sensor, "package")
        self.assertEqual(render.gpu_temperature(gpu)[0], _("gpu.sensor.temp.package"))
        self.assertEqual(gpu.memory_temp_c, 60.0)
        self.assertFalse(gpu.no_temperature_sensor)
        textos = " ".join(n.message for n in draft.notes)
        self.assertNotIn(_("gpu.temp.none.note"), textos)
        self.assertNotIn(_("gpu.temp.package.note"), textos)

    def test_sin_hwmon_sigue_sin_temperatura(self):
        self.tarjeta(0, ranura="0000:00:02.0", vendor="0x8086", device="0x9bc8")
        (self.root / "i915").mkdir()
        (self.root / "pci0000:00" / "0000:00:02.0" / "driver").symlink_to(self.root / "i915")
        self.assertTrue(self.recolectar().freeze().gpus[0].no_temperature_sensor)


class TestEachResolutionUnderItsName(unittest.TestCase):
    """Where a card's running modes couldn't be asked, the monitor's
    preferred resolution is shown named so, not as the one it runs at."""

    def _table(self, dump):
        from silux.ui.pages.graphics import GpuSection
        from tests import pantalla
        from tests.test_equipos import EQUIPOS, foto

        snapshot = foto(EQUIPOS / dump)[0]
        app = qt.app()
        with pantalla.Ventana(snapshot) as window:
            window.select_section("Gráficos")
            app.processEvents()
            section = next(s for s in window.stack.currentWidget().findChildren(GpuSection)
                           if s.displays._cells and s.displays._cells[0][2].full_text() != "—")
            table = section.displays
            # A longer title takes two lines so as not to widen the table.
            header = table._grid.itemAtPosition(0, 2).widget().text().replace("\n", " ")
            return snapshot, header, table._cells[0][2].full_text()

    def test_without_its_running_mode_the_column_says_preferred(self):
        snapshot, header, cell = self._table("i5-3330")
        display = next(d for g in snapshot.gpus for d in g.displays if d.connected)
        self.assertIsNone(display.resolution)
        self.assertEqual(header, _("gpu.display.res.preferred"))
        self.assertEqual(cell, display.preferred_resolution)

    def test_with_it_the_column_is_the_resolution(self):
        snapshot, header, cell = self._table("5800x3d-noviembre")
        self.assertEqual(header, _("gpu.display.res"))
        self.assertIn(cell, {d.resolution for g in snapshot.gpus for d in g.displays})


class TestWhatAGpuIsCalled(unittest.TestCase):
    """pci.ids names a subsystem by what it was sold as: a card's own model,
    or for a GPU inside a machine, the machine. An HP EliteDesk 800 G1's HD
    Graphics 4600 was titled «EliteDesk 800 G1». And with no pci.ids on the
    system (a minimal Debian) an Intel GPU had no name, though Mesa's table
    ships with Silux."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.root = pathlib.Path(self._tmp.name)

    def _identity(self, ids, answers):
        from unittest import mock

        from silux.providers import drm
        from silux.providers.base import Draft

        for name, value in zip(("vendor", "device", "subsystem_vendor", "subsystem_device"), ids):
            (self.root / name).write_text(f"0x{value:04x}\n", encoding="utf-8")
        gpu = {}
        with mock.patch.object(drm.pciids, "lookup", return_value=answers):
            drm.DrmGpus._identity(gpu, self.root, Draft())
        return gpu

    def test_the_machine_is_no_name_for_its_graphics(self):
        # What the EliteDesk's pci.ids answered, from its report's annex.
        gpu = self._identity((0x8086, 0x0412, 0x103C, 0x1998), {
            (0x8086, 0x0412): ("Intel Corporation", "Xeon E3-1200 v3/4th Gen Core "
                               "Processor Integrated Graphics Controller"),
            (0x8086, 0x0412, 0x103C, 0x1998): ("Hewlett-Packard Company", "EliteDesk 800 G1"),
        })
        self.assertEqual(gpu["name"], "HD Graphics 4600")
        self.assertEqual(gpu["subsystem_name"], "Hewlett-Packard Company")

    def test_a_cards_own_model_still_names_it(self):
        # The RX 9070 XT's, as the 5800X3D's dump recorded them.
        gpu = self._identity((0x1002, 0x7550, 0x148C, 0x2435), {
            (0x1002, 0x7550): ("Advanced Micro Devices, Inc. [AMD/ATI]",
                               "Navi 48 [Radeon RX 9070/9070 XT/9070 GRE]"),
            (0x1002, 0x7550, 0x148C, 0x2435): ("Tul Corporation / PowerColor",
                                               "Radeon RX 9070 XT 16GB"),
        })
        self.assertEqual((gpu["name"], gpu["codename"]), ("Radeon RX 9070 XT 16GB", "Navi 48"))

    def test_without_pci_ids_mesa_names_an_intel_gpu(self):
        gpu = self._identity((0x8086, 0x9BC5, 0x1462, 0x7D23), {})
        self.assertEqual(gpu["name"], "UHD Graphics 630")

    def test_with_no_name_at_all_its_maker_and_kind(self):
        from silux import render
        from silux.model import Gpu

        self.assertEqual(render.gpu_name(Gpu(vendor="AMD", integrated=True)),
                         _("gpu.unnamed").format(brand="AMD", kind=_("gpu.unnamed.integrated")))
        self.assertEqual(render.gpu_name(Gpu(vendor="NVIDIA", integrated=False)),
                         _("gpu.unnamed").format(brand="NVIDIA", kind=_("gpu.unnamed.card")))
        self.assertEqual(render.gpu_name(Gpu(index=1)), _("sensor.dev.gpu").format(n=1))

    def test_home_names_it_without_pci_ids(self):
        from unittest import mock

        from tests import pantalla, qt
        from tests.test_equipos import EQUIPOS, foto

        qt.app()
        with mock.patch.object(drm.pciids, "lookup", return_value={}):
            snapshot = foto(EQUIPOS / "i5-10400")[0]
        with pantalla.Ventana(snapshot) as window:
            text = "\n".join(pantalla.textos_de(window.home_page))
        self.assertIn("UHD Graphics 630", text)
        self.assertNotIn(_("sensor.dev.gpu").format(n=0), text)


class TestWhatPermissionsWouldAdd(unittest.TestCase):
    """Home's GPU card said «Usage and power, with permissions» with the
    power already on it: an Intel integrated GPU's power is RAPL's, readable
    without permissions on some distributions. It says what's missing."""

    @classmethod
    def setUpClass(cls):
        import json
        import shutil

        from tests import qt
        from tests.test_equipos import EQUIPOS, foto

        qt.app()
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        dump = pathlib.Path(shutil.copytree(EQUIPOS / "i5-10400", f"{tmp.name}/i5-10400",
                                            symlinks=True))
        # The dump keeps one reading, so its RAPL stood still. Two of this
        # very machine (24 November 2026), a second apart, readable without
        # permissions on its Fedora: package, core, uncore (the UHD 630), DRAM.
        rapl = "sys/devices/virtual/powercap/intel-rapl/intel-rapl:0"
        readings = {f"{rapl}/energy_uj": (98193986965, 98197435808),
                    f"{rapl}/intel-rapl:0:0/energy_uj": (87806020699, 87808796266),
                    f"{rapl}/intel-rapl:0:1/energy_uj": (4763985606, 4764002147),
                    f"{rapl}/intel-rapl:0:2/energy_uj": (7974488557, 7975234038)}
        recorded = json.loads((dump / "grabado.json").read_text())
        recorded["segunda_lectura"] = {}
        for path, (first, second) in readings.items():
            (dump / path).write_text(f"{first}\n")
            recorded["segunda_lectura"]["/" + path] = f"{second}\n"
        (dump / "grabado.json").write_text(json.dumps(recorded))
        cls.snapshot = foto(dump)[0]

    def _home_gpu_text(self, snapshot) -> str:
        from tests import pantalla

        with pantalla.Ventana(snapshot) as window:
            return "\n".join(pantalla.textos_de(window.home_page.gpu))

    def test_with_the_power_read_only_the_usage_is_missing(self):
        self.assertIsNotNone(self.snapshot.gpus[0].power_w)
        text = self._home_gpu_text(self.snapshot)
        self.assertIn(_("home.gpu.locked.usage"), text)
        self.assertNotIn(_("home.gpu.locked"), text)

    def test_with_rapl_needing_root_both(self):
        from tests.test_equipos import EQUIPOS, shared_snapshot

        snapshot = shared_snapshot(EQUIPOS / "i5-1135g7")
        self.assertIsNotNone(snapshot.permission_note("cpu.power"))
        self.assertIn(_("home.gpu.locked"), self._home_gpu_text(snapshot))


class TestAnIntelGpusPowerInAContainer(unittest.TestCase):
    """Podman and Docker hide powercap: inside one, RAPL's note blamed the
    CPU («exposes no RAPL counters») and the GPU's power was a dash with no
    reason on its page."""

    @classmethod
    def setUpClass(cls):
        import shutil

        from tests import qt
        from tests.test_equipos import EQUIPOS, foto

        qt.app()
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        dump = pathlib.Path(shutil.copytree(EQUIPOS / "i5-10400", f"{tmp.name}/i5-10400",
                                            symlinks=True))
        # As podman shows it: no powercap, and its mark.
        shutil.rmtree(dump / "sys/devices/virtual/powercap")
        shutil.rmtree(dump / "sys/class/powercap")
        (dump / "run").mkdir(exist_ok=True)
        (dump / "run/.containerenv").write_text("")
        cls.snapshot = foto(dump)[0]

    def test_rapls_note_blames_the_container(self):
        note = next(n for n in self.snapshot.notes if n.path == "cpu.power")
        self.assertEqual(note.message, _("prov.rapl.container"))

    def test_the_gpus_page_says_why_its_power_is_missing(self):
        from tests import pantalla

        self.assertIsNone(self.snapshot.gpus[0].power_w)
        with pantalla.Ventana(self.snapshot) as window:
            window.select_section("Gráficos")
            text = "\n".join(pantalla.textos_de(window.stack.currentWidget()))
        self.assertIn(_("gpu.power.rapl.note"), text)
        self.assertIn(_("prov.rapl.container"), text)
