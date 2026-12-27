"""La medida del ancho de banda de la memoria.

Aquí sí se mide de verdad sobre la máquina que ejecuta los tests, porque la
medida es lo único que hay que probar y tarda una décima. Lo que no se hace es
exigir una cifra concreta: en un contenedor apretado o en una máquina virtual
sale lo que salga, y un test que dependa de eso falla los martes.
"""

import unittest
from unittest import mock

from silux import membench
from tests.architecture import needs_x86


def _largest_cache() -> int:
    """The largest cache of the machine running the tests, from sysfs; 2 MB
    where it says none."""
    import pathlib
    import re

    largest = 2 * 1024**2
    for size in pathlib.Path("/sys/devices/system/cpu").glob("cpu*/cache/index*/size"):
        if (found := re.fullmatch(r"(\d+)([KM]?)", size.read_text().strip())):
            factor = {"K": 1024, "M": 1024**2}.get(found.group(2), 1)
            largest = max(largest, int(found.group(1)) * factor)
    # No more than its RAM chain can be built from: with a bigger cache (a
    # CI runner's) the measurement skips the RAM and says so.
    return min(largest, membench.MAX_LINKS * membench.LINE // membench.TIMES_PAST_FOR_LATENCY // 2)


class TestVueltas(unittest.TestCase):
    """Se reparte por tiempo y no por número de vueltas.

    Con las tres que salían antes para el bloque de RAM, una tanda entera podía
    caer dentro de una interferencia: la cifra se movía un 15 % entre pasadas
    seguidas y quien pulsaba el botón veía otro número cada vez. Repartiendo
    por tiempo baja al 3 %.
    """

    def test_da_muchas_mas_vueltas_en_un_bloque_pequeño(self):
        libc = membench._libc()
        bloque = __import__("ctypes").create_string_buffer(2 * 1024**2)
        p = __import__("ctypes").addressof(bloque)
        with mock.patch.object(membench, "TIME_BUDGET_S", 0.02):
            with mock.patch.object(membench.time, "perf_counter",
                                   wraps=membench.time.perf_counter) as reloj:
                membench._best_pass(libc, p, 2 * 1024**2)
                pequeño = reloj.call_count
        self.assertGreater(pequeño, membench.MIN_PASSES * 2)

    def test_nunca_menos_del_minimo(self):
        """Con una sola vuelta, el mejor tiempo es el único tiempo."""
        import ctypes
        libc = membench._libc()
        bloque = ctypes.create_string_buffer(4 * 1024**2)
        with mock.patch.object(membench, "TIME_BUDGET_S", 0.0):
            with mock.patch.object(membench.time, "perf_counter",
                                   wraps=membench.time.perf_counter) as reloj:
                membench._best_pass(libc, ctypes.addressof(bloque), 4 * 1024**2)
        # Dos llamadas al reloj por vuelta.
        self.assertGreaterEqual(reloj.call_count, membench.MIN_PASSES * 2)


class TestMedidaDeVerdad(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Una medida con una caché de 8 MB, para los dos tests que miran su
        # resultado desde un lado distinto. Las demás de esta clase cambian
        # lo que se le pide, y cada una es la suya.
        cls.con_cache = membench.in_this_process(cache_bytes=8 * 1024**2)

    def test_mide_la_ram_de_esta_maquina(self):
        ram = [m for m in self.con_cache.measurements if m.where == "ram"]
        self.assertEqual(len(ram), 1)
        self.assertGreater(ram[0].bandwidth_bytes, 0)

    def test_y_la_cache_cuando_es_bastante_grande(self):
        self.assertEqual([m.where for m in self.con_cache.measurements], ["techo", "ram"])

    def test_una_cache_diminuta_no_se_mide(self):
        """Por debajo de un mega la llamada pesa más que la memoria.

        Una llamada cuesta 570 ns; en un bloque de 32 KB eso es casi todo el
        tiempo, y la cifra hablaría de ctypes y no del equipo.
        """
        r = membench.in_this_process(cache_bytes=512 * 1024)
        self.assertEqual([m.where for m in r.measurements], ["ram"])

    def test_sin_saber_la_cache_se_mide_la_ram_igual(self):
        r = membench.in_this_process(cache_bytes=None)
        self.assertEqual([m.where for m in r.measurements], ["ram"])

    def test_el_bloque_de_ram_se_sale_de_la_cache(self):
        """Si cupiera dentro, se estaría midiendo la caché otra vez."""
        cache = 4 * 1024**2
        r = membench.in_this_process(cache_bytes=cache)
        ram = [m for m in r.measurements if m.where == "ram"][0]
        self.assertGreaterEqual(ram.bytes_, cache * membench.TIMES_PAST_CACHE)


class TestCuandoNoSePuede(unittest.TestCase):
    def test_una_cache_enorme_pediria_demasiado(self):
        """Hay Threadripper con 256 MB: el triple no lo pide un programa así."""
        r = membench.in_this_process(cache_bytes=400 * 1024**2)
        self.assertEqual(r.reason, "cache_enorme")
        self.assertNotIn("ram", [m.where for m in r.measurements])

    def test_con_la_memoria_justa_no_se_mide(self):
        """Medir no puede ser el motivo de que algo se vaya a la swap."""
        with mock.patch.object(membench, "_available_memory",
                               return_value=64 * 1024**2):
            r = membench.in_this_process(cache_bytes=8 * 1024**2)
        self.assertEqual(r.reason, "sin_memoria")

    def test_pero_lo_que_ya_se_midio_se_conserva(self):
        with mock.patch.object(membench, "_available_memory",
                               return_value=64 * 1024**2):
            r = membench.in_this_process(cache_bytes=8 * 1024**2)
        self.assertEqual([m.where for m in r.measurements], ["techo"])

    def test_si_no_se_puede_leer_meminfo_se_sigue(self):
        with mock.patch.object(membench, "_available_memory", return_value=None):
            r = membench.in_this_process(cache_bytes=8 * 1024**2)
        self.assertIsNone(r.reason)


class TestEnOtroProceso(unittest.TestCase):
    """Para salirse de una caché de 96 MB hace falta un bloque de casi 300, y
    el programa entero tiene un presupuesto de 300."""

    def test_el_hijo_devuelve_lo_mismo_que_medir_aqui(self):
        r = membench.query(8 * 1024**2)
        self.assertIsNone(r.reason)
        self.assertEqual([m.where for m in r.measurements], ["techo", "ram"])
        self.assertTrue(all(m.bandwidth_bytes > 0 for m in r.measurements))

    def test_si_el_hijo_no_sale_adelante_se_dice(self):
        with mock.patch.object(membench.subprocess, "run",
                               side_effect=OSError):
            self.assertEqual(membench.query(0).reason, "no_arranco")

    def test_una_salida_que_no_es_json_no_revienta(self):
        falso = mock.Mock(returncode=0, stdout=b"esto no es json")
        with mock.patch.object(membench.subprocess, "run", return_value=falso):
            self.assertEqual(membench.query(0).reason, "no_arranco")

    def test_ni_una_salida_vacia(self):
        falso = mock.Mock(returncode=0, stdout=b"")
        with mock.patch.object(membench.subprocess, "run", return_value=falso):
            self.assertEqual(membench.query(0).reason, "no_arranco")



class TestElTeorico(unittest.TestCase):
    """La multiplicación con la que se compara lo medido.

    Sirve para saber cuánto se aprovecha; sola no dice gran cosa, porque
    ninguna máquina llega a su teórico.
    """

    @staticmethod
    def _modulo(locator, mts=3200):
        from silux.model import MemoryModule
        return MemoryModule(locator=locator, populated=True, configured_mts=mts)

    def test_dos_canales_dan_el_doble(self):
        from silux import render
        # Los del ThinkPad: dos controladores y los dos llaman «A» a su canal.
        dos = (self._modulo("Controller0-ChannelA"),
               self._modulo("Controller1-ChannelA-DIMM0"))
        self.assertEqual(render.memory_theoretical_bandwidth(dos),
                         3200 * 1_000_000 * 8 * 2)

    def test_uno_solo_da_la_mitad(self):
        from silux import render
        uno = (self._modulo("Controller0-ChannelA"),)
        self.assertEqual(render.memory_theoretical_bandwidth(uno),
                         3200 * 1_000_000 * 8)

    def test_sin_saber_los_canales_no_se_calcula(self):
        """Suponer dos doblaría el porcentaje de una máquina en canal único."""
        from silux import render
        ciegos = (self._modulo("BANK 0"), self._modulo("BANK 1"))
        self.assertIsNone(render.memory_theoretical_bandwidth(ciegos))

    def test_manda_el_modulo_mas_lento(self):
        """El controlador iguala a la baja lo que le pongan."""
        from silux import render
        mezcla = (self._modulo("Controller0-ChannelA", 3200),
                  self._modulo("Controller1-ChannelA", 2666))
        self.assertEqual(render.memory_theoretical_bandwidth(mezcla),
                         2666 * 1_000_000 * 8 * 2)

    def test_a_channel_is_as_wide_as_its_memory(self):
        """An LG gram's eight LPDDR4X devices (December 2026): 273 GB/s,
        eight bytes per channel, when an LPDDR4 channel is 16 bits
        (JESD209-4): 68.3 GB/s. SMBIOS's data width says it; without it, an
        LPDDR's isn't worked out, and a DIMM's is 64 bits."""
        import dataclasses

        from silux import render
        from silux.model import MemoryModule
        lpddr = tuple(MemoryModule(locator=f"Controller {c} Channel {letter}",
                                   populated=True, configured_mts=4266, type="LPDDR4")
                      for c in (0, 1) for letter in "ABCD")
        wide = tuple(dataclasses.replace(m, data_width=16) for m in lpddr)
        self.assertEqual(render.memory_theoretical_bandwidth(wide), 4266 * 1_000_000 * 2 * 8)
        self.assertIsNone(render.memory_theoretical_bandwidth(lpddr))
        dimm = (dataclasses.replace(self._modulo("ChannelA-DIMM0"), data_width=64),
                dataclasses.replace(self._modulo("ChannelB-DIMM0"), data_width=64))
        self.assertEqual(render.memory_theoretical_bandwidth(dimm), 3200 * 1_000_000 * 8 * 2)

    def test_la_fraccion_sale_en_tanto_por_ciento(self):
        from silux import render
        self.assertEqual(
            render.memory_bandwidth_share(42_000_000_000, 51_200_000_000), 82.0)

    def test_sin_uno_de_los_dos_no_hay_fracción(self):
        from silux import render
        self.assertIsNone(render.memory_bandwidth_share(42_000_000_000, None))
        self.assertIsNone(render.memory_bandwidth_share(None, 51_200_000_000))


class TestTheBlockCanHaveHugePages(unittest.TestCase):
    """The measured block must be private memory: shared anonymous memory only
    gets huge pages where shmem THP is on, and without them the TLB misses
    went into the latency (RAM 72 ns instead of 62 on Fedora)."""

    def test_it_is_not_shared(self):
        from silux import membench

        reserva = membench._reserve(4 << 20)
        self.assertIsNotNone(reserva)
        _mapa, base = reserva
        flags = None
        with open("/proc/self/smaps", encoding="ascii", errors="replace") as smaps:
            dentro = False
            for linea in smaps:
                campos = linea.split()
                if "-" in campos[0] and len(campos) >= 5:
                    inicio, fin = (int(x, 16) for x in campos[0].split("-"))
                    dentro = inicio <= base < fin
                elif dentro and linea.startswith("VmFlags:"):
                    flags = campos[1:]
                    break
        self.assertIsNotNone(flags, "the block is not in /proc/self/smaps")
        self.assertNotIn("sh", flags)

if __name__ == "__main__":
    unittest.main()


# How much faster than the level before it a level may come out. On a shared
# virtual machine, the CI's, the L3 measured goes almost to RAM, and noise
# turned the order: 122.6 ns against 119.6 on 11 December 2026. A chain that
# fits in a cache comes out far below the level it should be.
NOISE = 0.05


def _out_of_order(times: list[float], noise: float = NOISE) -> list[tuple[float, float]]:
    """Each level that took clearly less than the one before it, with it."""
    return [(before, after) for before, after in zip(times, times[1:])
            if after < before * (1 - noise)]


class TestTheOrderOfTheLevels(unittest.TestCase):
    """The rule `TestLatencias` measures with, on figures already measured."""

    def test_the_ci_s_l3_as_slow_as_ram_is_not_a_false_measure(self):
        # The CI's run of 11 December 2026: L1, L2, L3 and RAM.
        self.assertEqual(_out_of_order([1.1, 3.8, 122.6, 119.6]), [])

    def test_ram_measured_inside_a_cache_still_is(self):
        # A RAM chain that fits in the L3 measures the L3 again, or less.
        self.assertEqual(_out_of_order([0.9, 2.7, 12.3, 10.0]), [(12.3, 10.0)])


class TestWithoutX86(unittest.TestCase):
    """This measure's code is an x86-64's: elsewhere the native module's is
    the only one (`tests/test_memtest.py`), and this one says so."""

    def test_the_latencies_arent_tried(self):
        with mock.patch.object(membench.rawcpuid, "is_supported", return_value=False):
            self.assertEqual(membench.measure_latencies([("L1", 32 * 1024)]), ((), "no_x86"))


@needs_x86("it runs twelve bytes of its machine code")
class TestLatencias(unittest.TestCase):
    """Lo que tarda un acceso que el procesador no puede adelantar.

    Se mide con un fragmento de código máquina —doce bytes que persiguen
    punteros— porque en Python el intérprete cuesta más que el propio acceso.
    Las cifras de este equipo, un 5800X3D, salieron 0,9 · 2,7 · 12,3 · 80,6 ns
    contra los 0,9 · 2,7 · 12,4 · 66,1 que da AIDA64 en la misma pieza con
    memoria más rápida.
    """

    # L1 y L2 de juguete: lo que se prueba es el reparto. La L3, la de verdad
    # (`_largest_cache`): la «RAM» se mide con un bloque varias veces la
    # caché que se le da, y con una de 2 MB eran 64 MB, que caben en los
    # 96 MB de un 5800X3D. Medía la L3 dos veces y el orden salía al azar.
    NIVELES = [("L1", 32 * 1024), ("L2", 256 * 1024)]

    @classmethod
    def setUpClass(cls):
        cls.NIVELES = cls.NIVELES + [("L3", _largest_cache())]
        # Una sola medida para todos los que miran el mismo resultado: medir
        # de verdad cuesta un segundo por tanda y eran siete tandas iguales.
        cls.salidas, cls.motivo = membench.measure_latencies(cls.NIVELES)

    def test_mide_un_nivel_por_cada_cache_y_la_ram(self):
        self.assertIsNone(self.motivo)
        self.assertEqual([l.level for l in self.salidas],
                         ["L1", "L2", "L3", "RAM"])

    def test_todas_dan_un_tiempo_positivo(self):
        self.assertTrue(all(l.nanoseconds > 0 for l in self.salidas))

    def test_cada_nivel_tarda_mas_que_el_anterior(self):
        """Es la comprobación que cazaría una medida falsa de raíz.

        Si la cadena de la RAM cupiera en la caché, saldría más rápida que la
        L3 y esto lo vería. Pasó: con menos saltos que líneas salían 28 ns
        donde hay 76.
        """
        tiempos = [l.nanoseconds for l in self.salidas]
        self.assertEqual(_out_of_order(tiempos), [],
                         f"los niveles no van de menos a más: {tiempos}")

    def test_el_bloque_de_la_ram_no_cabe_en_la_cache(self):
        ram = [l for l in self.salidas if l.level == "RAM"][0]
        mayor = max(tam for _, tam in self.NIVELES)
        self.assertGreaterEqual(ram.bytes_, mayor * membench.TIMES_PAST_FOR_LATENCY)

    def test_el_bloque_de_una_cache_no_pasa_del_tope(self):
        """La L3 de un Zen 3 es caché de víctimas: con la mitad de sus 96 MB
        recorridos al azar da 66 ns donde tiene que dar 12.

        Con el tope de eslabones a cero se salta la RAM, que para una caché de
        96 MB pide un bloque de 192 y se lleva casi cuatro segundos: aquí lo
        que se comprueba es el tamaño del bloque de la caché.
        """
        with mock.patch.object(membench, "MAX_LINKS", 500_000):
            salidas, _motivo = membench.measure_latencies([("L3", 96 * 1024**2)])
        l3 = [l for l in salidas if l.level == "L3"][0]
        self.assertLessEqual(l3.bytes_, membench.MAX_CACHE_BLOCK)

    def test_una_cache_enorme_deja_sin_latencia_de_ram_y_lo_dice(self):
        salidas, motivo = membench.measure_latencies([("L3", 900 * 1024**2)])
        self.assertEqual(motivo, "cadena_enorme")
        self.assertNotIn("RAM", [l.level for l in salidas])

    def test_si_el_sistema_prohibe_ejecutar_memoria_se_dice(self):
        """Pasa bajo políticas SELinux estrictas y en algunos sandboxes."""
        with mock.patch.object(membench.rawcpuid, "executable_page",
                               side_effect=RuntimeError("mprotect")):
            salidas, motivo = membench.measure_latencies(self.NIVELES)
        self.assertEqual((salidas, motivo), ((), "sin_ejecutable"))

    def test_sin_niveles_solo_mide_la_ram(self):
        salidas, _motivo = membench.measure_latencies([])
        self.assertEqual([l.level for l in salidas], ["RAM"])
