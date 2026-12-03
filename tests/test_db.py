"""La identificación: puntuación, patrones de marca y sockets."""

import unittest

from silux import db


class TestPatrones(unittest.TestCase):
    def test_almohadilla_es_un_digito(self):
        regex = db._compile_pattern("Core(TM) i5-10###")
        self.assertTrue(regex.search("Intel(R) Core(TM) i5-10400 @ 2.90GHz"))
        self.assertFalse(regex.search("Intel(R) Core(TM) i5-9400"))

    def test_punto_es_cualquier_caracter(self):
        self.assertTrue(db._compile_pattern("Ryzen . 5800X").search("AMD Ryzen 7 5800X"))

    def test_corchetes_son_literales_no_rangos(self):
        regex = db._compile_pattern("Xeon[(R)]")
        self.assertTrue(regex.search("Xeon("))
        self.assertFalse(regex.search("Xeon-"))

    def test_letters_match_whatever_their_case(self):
        # As libcpuid, which compares both sides in lower case: Intel writes
        # «E3-1270 V2» and the pattern says «v2».
        self.assertTrue(db._compile_pattern("Xeon(R) E3-#### v2").search("Intel(R) Xeon(R) E3-1270 V2"))
        self.assertTrue(db._compile_pattern("[vV]2").search("v2"))

    def test_normalizacion_quita_relleno(self):
        self.assertEqual(
            db.normalize_brand("Intel(R) Core(TM) i5-10400 CPU @ 2.90GHz"),
            "Intel(R) Core(TM) i5-10400 @ 2.90GHz",
        )
        self.assertEqual(
            db.normalize_brand("AMD Ryzen 7 5800X 8-Core Processor"),
            "AMD Ryzen 7 5800X 8-Core",
        )


class TestPuntuacion(unittest.TestCase):
    def _entrada(self, **kwargs):
        base = {"f": -1, "m": -1, "s": -1, "xf": -1, "xm": -1, "nc": -1,
                "l2": -1, "l3": -1, "bp": None, "bs": 0}
        base.update(kwargs)
        return base

    def test_campos_en_minus_uno_no_puntuan(self):
        prueba = {"f": 6, "m": 5, "s": 3, "xf": 6, "xm": 165, "nc": 6, "l2": 256, "l3": 12288}
        self.assertEqual(db._score(self._entrada(), prueba, ""), 0)

    def test_cada_campo_vale_lo_documentado(self):
        prueba = {"f": 6, "m": 5, "s": 3, "xf": 6, "xm": 165, "nc": 6, "l2": 256, "l3": 12288}
        self.assertEqual(db._score(self._entrada(f=6), prueba, ""), 2)
        self.assertEqual(db._score(self._entrada(l3=12288), prueba, ""), 1)
        self.assertEqual(db._score(self._entrada(f=6, m=5, nc=6), prueba, ""), 6)

    def test_la_marca_desempata(self):
        prueba = {"f": 6, "m": 5, "s": 3, "xf": 6, "xm": 165, "nc": 6, "l2": -1, "l3": -1}
        entrada = self._entrada(f=6, bp="Core(TM) i5-10###", bs=8)
        self.assertEqual(db._score(entrada, prueba, "Intel(R) Core(TM) i5-10400 @ 2.90GHz"), 10)
        self.assertEqual(db._score(entrada, prueba, "Intel(R) Core(TM) i9-10900K"), 2)


@unittest.skipUnless(db.available(), "hace falta generar la base con tools/gen_cpu_db.py")
class TestBaseReal(unittest.TestCase):
    def test_identifica_un_comet_lake(self):
        ident = db.identify_x86(
            vendor_id="GenuineIntel", family=6, model=5, stepping=3,
            ext_family=6, ext_model=165, cores=6,
            brand="Intel(R) Core(TM) i5-10400 CPU @ 2.90GHz",
            l2_kb=256, l3_kb=12288,
        )
        self.assertTrue(ident.matched)
        self.assertIn("Comet Lake", ident.codename)
        self.assertIn("nm", ident.technology)

    def test_sockets_por_microarquitectura(self):
        casos = {
            "Core i5 (Comet Lake-S)": "LGA 1200",
            "Core i9 (Raptor Lake-S)": "LGA 1700",
            "Core Ultra 9 (Arrow Lake-S)": "LGA 1851",
        }
        for codename, esperado in casos.items():
            with self.subTest(codename=codename):
                self.assertEqual(db.find_socket("GenuineIntel", codename, ""), esperado)

    def test_fabricante_desconocido_no_revienta(self):
        ident = db.identify_x86(vendor_id="AcmeCPU", family=1, model=1, stepping=1,
                                ext_family=1, ext_model=1, cores=1)
        self.assertFalse(ident.matched)


if __name__ == "__main__":
    unittest.main()


class TestElSilicioMandaSobreElNombre(unittest.TestCase):
    """La familia y el modelo no admiten interpretación; la marca sí.

    Un probador con un Ryzen 7 7445HS (familia 25, modelo 0x7C) vio «Dragon
    Range», que es el modelo 0x61. Casó porque el patrón de marca «Ryzen 7
    7###H» de esa entrada le encajaba el nombre comercial, y el modelo, que no
    cuadraba, solo restaba puntos en vez de descartarla. El resultado era un
    nombre en clave, una litografía y un encapsulado de otro chip, dados con
    toda seguridad. Es peor que no saberlo.
    """

    def test_un_modelo_que_no_cuadra_descarta_la_entrada(self):
        # El caso del probador: su modelo es el 0x7C y la entrada de Dragon
        # Range es del 0x61, así que esa entrada queda fuera aunque su patrón
        # de marca encaje. Lo identifica la tabla por rangos, y con el nombre
        # correcto.
        resultado = db.identify_x86(
            vendor_id="AuthenticAMD", family=15, model=12, stepping=0,
            ext_family=25, ext_model=124, cores=6,
            brand="AMD Ryzen 7 7445HS w/ Radeon 740M Graphics",
            l2_kb=1024, l3_kb=16384,
        )
        self.assertNotIn("Dragon Range", resultado.codename or "")
        self.assertEqual(resultado.codename, "Phoenix")

    def test_a_base_model_that_does_not_match_discards_the_row(self):
        # QEMU's virtual CPU in a tester's KVM guest (0x00060FB1, model 0xB):
        # the Cranford row (model 4) won on family and stepping alone.
        result = db.identify_x86(
            vendor_id="GenuineIntel", family=15, model=0xB, stepping=1,
            ext_family=15, ext_model=0x6B, cores=4,
            brand="QEMU Virtual CPU version 2.5+", l2_kb=4096, l3_kb=16384,
        )
        self.assertFalse(result.matched)
        self.assertIsNone(result.codename)

    def test_nor_on_a_row_whose_extended_model_is_not_declared(self):
        # Family 6, model 0x6D: no row has it, and Kentsfield's (model 0xF)
        # used to win on family alone.
        result = db.identify_x86(
            vendor_id="GenuineIntel", family=6, model=0xD, stepping=3,
            ext_family=6, ext_model=0x6D, cores=4, brand="Common KVM processor",
            l2_kb=4096, l3_kb=16384,
        )
        self.assertNotIn("Kentsfield", result.codename or "")
        self.assertFalse(result.matched)

    def test_lo_que_sí_cuadra_se_sigue_identificando(self):
        resultado = db.identify_x86(
            vendor_id="AuthenticAMD", family=15, model=1, stepping=2,
            ext_family=25, ext_model=33, cores=8,
            brand="AMD Ryzen 7 5800X3D 8-Core Processor",
            l2_kb=512, l3_kb=98304,
        )
        self.assertTrue(resultado.matched)
        self.assertIn("Vermeer", resultado.codename)

    def test_una_familia_de_otra_epoca_no_puede_ganar(self):
        # Antes de exigir la familia, un Ryzen sin entrada acababa
        # identificándose como un K6-2 de 250 nm.
        resultado = db.identify_x86(
            vendor_id="AuthenticAMD", family=15, model=99, stepping=0,
            ext_family=25, ext_model=250, cores=6, brand="AMD Ryzen 7 Futuro",
            l2_kb=1024, l3_kb=16384,
        )
        self.assertIsNone(resultado.codename)

    def test_el_comodin_de_libcpuid_no_es_una_identificacion(self):
        # libcpuid usa «Unknown …» para lo que no reconoce. Enseñarlo sería
        # contestar «no lo sé» con cara de saberlo. Aquí se usa una familia que
        # tampoco cubre la tabla por rangos, para que no haya red de seguridad.
        resultado = db.identify_x86(
            vendor_id="AuthenticAMD", family=15, model=9, stepping=0,
            ext_family=99, ext_model=200, cores=6, brand="AMD Ryzen del futuro",
            l2_kb=1024, l3_kb=16384,
        )
        self.assertIsNone(resultado.codename)
        self.assertFalse(resultado.matched)


class TestTablaPorRangos(unittest.TestCase):
    """La red de seguridad para lo que libcpuid todavía no cubre.

    Su tabla va por modelo concreto y tarda meses en incorporar lo recién
    salido, así que un procesador nuevo se queda sin nombre en clave ni
    litografía. El fabricante documenta rangos enteros: toda la familia 19h de
    la 0x70 a la 0x7F es Phoenix. Una regla por rango cubre lo que vendrá.
    """

    def test_cubre_un_modelo_que_la_tabla_por_modelo_no_tiene(self):
        from unittest import mock
        # One AMD doesn't list either: amd.com's row would come first.
        with mock.patch.object(db, "amd_model", return_value=None):
            resultado = db.identify_x86(
                vendor_id="AuthenticAMD", family=15, model=12, stepping=0,
                ext_family=25, ext_model=124, cores=6, brand="AMD Ryzen 7 7445HS",
                l2_kb=1024, l3_kb=16384,
            )
        self.assertEqual(resultado.codename, "Phoenix")
        self.assertEqual(resultado.technology, "TSMC N4")

    def test_no_pisa_lo_que_la_tabla_por_modelo_sí_sabe(self):
        # Un Vermeer identificado por modelo conserva su nombre completo, que
        # es más preciso que el de la microarquitectura a secas.
        resultado = db.identify_x86(
            vendor_id="AuthenticAMD", family=15, model=1, stepping=2,
            ext_family=25, ext_model=33, cores=8,
            brand="AMD Ryzen 7 5800X3D 8-Core Processor", l2_kb=512, l3_kb=98304,
        )
        self.assertIn("Vermeer", resultado.codename)

    def test_de_ahí_sale_también_el_encapsulado(self):
        from unittest import mock
        # For a model AMD doesn't list; for one it does, its own row wins
        # (test_amd_table).
        with mock.patch.object(db, "amd_model", return_value=None):
            self.assertEqual(db.find_socket("AuthenticAMD", "Phoenix",
                                            "AMD Ryzen 7 7445HS"), "FP7/FP8")

    def test_una_familia_que_no_está_en_ninguna_tabla(self):
        resultado = db.identify_x86(
            vendor_id="AuthenticAMD", family=15, model=9, stepping=0,
            ext_family=99, ext_model=200, cores=6, brand="AMD Ryzen inventado",
            l2_kb=-1, l3_kb=-1,
        )
        self.assertIsNone(resultado.codename)

    def test_las_reglas_no_se_solapan(self):
        # Dos reglas que cubran el mismo modelo harían que el nombre dependiera
        # del orden del archivo.
        from silux.db import _load_families
        vistos = set()
        for regla in _load_families():
            for modelo in range(regla["from"], regla["to"] + 1):
                clave = (regla["vendor"], regla["family"], modelo)
                self.assertNotIn(clave, vistos, f"solapan en {clave}")
                vistos.add(clave)


class TestEmpateEnLaTablaDeIdentificacion(unittest.TestCase):
    """Cuando varias entradas puntúan igual, el orden del archivo no decide.

    Salió de la captura de un usuario: un Ryzen 5 5600G identificado como
    «Ryzen 9 PRO (Cezanne)». Las doce entradas de ese silicio —familia,
    modelo y extensiones idénticas— solo se distinguen por el patrón de la
    cadena de marca, y todos los de libcpuid terminan en H o en U, que son
    los de portátil. Un 5600G es de sobremesa y acaba en G, así que no casa
    con ninguno, las doce quedan empatadas con la puntuación del silicio y
    ganaba la primera del archivo. El orden de la tabla no es un criterio:
    es el orden en que las escribió otro.
    """

    # Los valores con los que se presenta un Cezanne por CPUID.
    CEZANNE = dict(vendor_id="AuthenticAMD", family=15, model=0, stepping=0,
                   ext_family=25, ext_model=80)

    def _codename(self, brand: str, cores: int) -> str:
        from silux import db

        return db.identify_x86(**self.CEZANNE, cores=cores, brand=brand).codename

    def test_un_5600g_no_se_convierte_en_un_ryzen_9_pro(self):
        codename = self._codename("AMD Ryzen 5 5600G with Radeon Graphics", 6)
        self.assertIsNotNone(codename)
        self.assertNotIn("Ryzen 9", codename)
        self.assertNotIn("PRO", codename)
        self.assertIn("Cezanne", codename)

    def test_toda_la_serie_de_sobremesa_da_el_nombre_del_chip(self):
        """Sin gama comercial: es lo único que se puede afirmar de las doce."""
        for marca, nucleos in (("AMD Ryzen 3 5300G with Radeon Graphics", 4),
                               ("AMD Ryzen 5 5600G with Radeon Graphics", 6),
                               ("AMD Ryzen 7 5700G with Radeon Graphics", 8)):
            with self.subTest(marca=marca):
                self.assertEqual(self._codename(marca, nucleos), "Cezanne")

    def test_los_que_si_casan_por_marca_conservan_su_gama(self):
        """El arreglo no puede quitar precisión donde ya la había."""
        self.assertEqual(
            self._codename("AMD Ryzen 9 5900HX with Radeon Graphics", 8),
            "Ryzen 9 (Cezanne)")
        self.assertEqual(
            self._codename("AMD Ryzen 5 5600U with Radeon Graphics", 6),
            "Ryzen 5 (Cezanne)")

    def test_el_mismo_silicio_con_otro_nombre_sigue_saliendo(self):
        """Barceló es este chip revendido, y su patrón sí casa."""
        self.assertEqual(
            self._codename("AMD Ryzen 7 5825U with Radeon Graphics", 8),
            "Ryzen 7 (Barceló)")
