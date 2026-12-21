"""Con «Movimiento fluido», las barras llegan a su dato en un momento; las
cifras, en el acto.

Cada barra sale del largo que se ve ahora y llega al dato nuevo en
`Deslizador.DURACION` (entre 150 y 200 ms), frenando al final. Un dato que
llega a media animación sigue desde donde esté la barra. El primer dato, y el
de una barra que no está a la vista, se ponen sin animar. La cifra de al lado
salta al dato real. Apagado, la barra salta también. Con la barra espaciadora
se congela todo: el temporizador se para.

El tiempo es un reloj de mentira que el test adelanta a mano
(`Deslizador.reloj`): con el de verdad, el resultado dependería de lo
cargada que esté la máquina.
"""

import dataclasses
import unittest

from silux import render
from unittest import mock

from tests import qt
from tests.interval import later


class Reloj:
    """Un reloj que solo avanza cuando se le dice."""

    def __init__(self):
        self.ahora = 1000.0

    def __call__(self):
        return self.ahora

    def pasar(self, segundos):
        self.ahora += segundos


def con_reloj(test):
    """Pone el reloj de mentira y el ajuste encendido, y los deja como
    estaban al acabar."""
    from silux.ui.widgets import Deslizador
    reloj = Reloj()
    test.addCleanup(setattr, Deslizador, "reloj", Deslizador.__dict__["reloj"])
    test.addCleanup(setattr, Deslizador, "fluido", Deslizador.fluido)
    Deslizador.reloj = staticmethod(reloj)
    Deslizador.fluido = True
    return reloj


class TestElDeslizador(unittest.TestCase):
    def setUp(self):
        from silux.ui.widgets import Deslizador
        self.D = Deslizador
        self.reloj = con_reloj(self)

    def test_dura_lo_que_un_parpadeo(self):
        self.assertGreaterEqual(self.D.DURACION, 0.15)
        self.assertLessEqual(self.D.DURACION, 0.20)

    def test_apagado_salta(self):
        self.D.fluido = False
        d = self.D(0.2)
        d.fijar(0.8)
        self.assertAlmostEqual(d.valor(), 0.8)
        self.assertFalse(d.moviendose())

    def test_sale_de_donde_se_ve_y_no_de_cero(self):
        d = self.D(0.2)
        d.fijar(0.8)
        self.assertAlmostEqual(d.valor(), 0.2)

    def test_frena_al_final(self):
        """En la primera mitad del tiempo hace mucho más de la mitad del camino."""
        d = self.D(0.0)
        d.fijar(1.0)
        self.reloj.pasar(self.D.DURACION / 2)
        self.assertGreater(d.valor(), 0.8)
        self.assertLess(d.valor(), 1.0)

    def test_llega_y_se_para(self):
        d = self.D(0.2)
        d.fijar(0.8)
        self.assertTrue(d.avanzar())
        self.reloj.pasar(self.D.DURACION)
        self.assertAlmostEqual(d.valor(), 0.8)
        # Un último fotograma para pintarla en su sitio, y quieta.
        self.assertTrue(d.avanzar())
        self.assertFalse(d.moviendose())
        self.assertFalse(d.avanzar())

    def test_un_dato_a_media_animacion_sigue_desde_donde_esta(self):
        d = self.D(0.0)
        d.fijar(1.0)
        self.reloj.pasar(self.D.DURACION / 3)
        a_medias = d.valor()
        self.assertTrue(0.0 < a_medias < 1.0)
        d.fijar(0.0)
        self.assertAlmostEqual(d.valor(), a_medias)
        self.reloj.pasar(self.D.DURACION)
        self.assertAlmostEqual(d.valor(), 0.0)

    def test_el_primer_dato_no_se_anima(self):
        d = self.D()
        d.fijar(0.6)
        self.assertAlmostEqual(d.valor(), 0.6)
        self.assertFalse(d.moviendose())

    def test_fuera_de_la_vista_no_se_anima(self):
        d = self.D(0.2)
        d.fijar(0.6, animar=False)
        self.assertAlmostEqual(d.valor(), 0.6)

    def test_el_mismo_dato_no_reinicia_nada(self):
        d = self.D(0.2)
        d.fijar(0.8)
        self.reloj.pasar(self.D.DURACION / 3)
        antes = d.valor()
        self.assertFalse(d.fijar(0.8))
        self.assertAlmostEqual(d.valor(), antes)


class TestLasBarrasDeVerdad(unittest.TestCase):
    def setUp(self):
        from silux.ui import theme
        self.app = qt.app()
        self.paleta = theme.palette_for(self.app, "dark")
        self.reloj = con_reloj(self)

    def a_la_vista(self, widget):
        self.addCleanup(widget.deleteLater)
        widget.resize(400, 120)
        widget.show()
        self.app.processEvents()
        return widget

    def test_la_cifra_salta_y_la_barra_sale_de_donde_esta(self):
        from silux.ui.widgets import Deslizador
        lista = self.a_la_vista(lista_con(self.paleta, "Render"))
        lista.set("Render", 0.2)
        barra = lista._rows["Render"][1]
        self.assertAlmostEqual(barra.shown_fraction(), 0.2, msg="el primer dato, sin animar")
        lista.set("Render", 0.8)
        self.assertEqual(lista.text_of("Render"), "80 %")
        self.assertAlmostEqual(barra.fraction(), 0.8)
        self.assertAlmostEqual(barra.shown_fraction(), 0.2)
        self.reloj.pasar(Deslizador.DURACION)
        barra.advance(0.2)
        self.assertFalse(barra.advance(0.2), "llegó: ya no pide fotogramas")
        self.assertAlmostEqual(barra.shown_fraction(), 0.8)

    def test_un_renglon_que_vuelve_no_se_desliza_desde_lo_que_ya_no_se_veia(self):
        lista = self.a_la_vista(lista_con(self.paleta, "Consumo"))
        lista.set("Consumo", 0.7)
        lista.set("Consumo", None)
        lista.set("Consumo", 0.1)
        self.assertAlmostEqual(lista._rows["Consumo"][1].shown_fraction(), 0.1)

    def test_la_de_memoria_tambien(self):
        from silux.ui.widgets import StackedBar
        barra = self.a_la_vista(StackedBar(self.paleta))
        barra.set_segments([render.Segment("apps", "Aplicaciones", 2.0, "accent")], 10.0)
        barra.set_segments([render.Segment("apps", "Aplicaciones", 6.0, "accent")], 10.0)
        self.assertAlmostEqual(barra._largos["apps"].valor(), 0.2)
        self.assertTrue(barra.advance(0.1))
        self.reloj.pasar(1.0)
        barra.advance(0.2)
        self.assertAlmostEqual(barra._largos["apps"].valor(), 0.6)
        self.assertFalse(barra.advance(0.3))

    def test_la_de_cada_hilo_tambien(self):
        from silux.ui.corematrix import CoreMatrix
        matriz = self.a_la_vista(CoreMatrix(self.paleta))
        # Lo que manda la página CPU (cpulive.py) para cada hilo: con una
        # clave de menos, la matriz no se puede pintar.
        hilo = {"name": "CPU 0", "detail": "4.45 GHz", "detail_short": "4.45 GHz",
                "history": (), "starred": False}
        matriz.set_cores([dict(hilo, usage=10.0)])
        uso = matriz._usos[0]
        matriz.set_cores([dict(hilo, usage=90.0)])
        self.assertIs(matriz._usos[0], uso, "se reutiliza, no se recrea")
        self.assertAlmostEqual(uso.valor(), 10.0)
        self.reloj.pasar(1.0)
        matriz.advance(0.5)
        self.assertAlmostEqual(uso.valor(), 90.0)

    def test_mientras_se_mueven_las_barras_no_se_rehace_el_historial(self):
        """Las curvas de cada hilo cambian con cada muestra; las barras, entre
        medias. Rehacer dieciséis curvas en cada fotograma de una barra era la
        mitad de lo que gastaba la página CPU con el movimiento fluido."""
        from PySide6.QtGui import QPixmap

        from silux.ui import corematrix
        from silux.ui.corematrix import CoreMatrix
        matriz = self.a_la_vista(CoreMatrix(self.paleta))
        historia = tuple(float(v % 50) for v in range(30))

        def hilos(uso, historia):
            # Lo que manda la página CPU (cpulive.py) para cada hilo.
            return [{"name": f"CPU {n}", "detail": "4.45 GHz  52°", "detail_short": "4.45 GHz",
                     "usage": uso, "history": historia, "starred": False} for n in range(4)]

        matriz.set_cores(hilos(10.0, historia))
        matriz.set_cores(hilos(90.0, historia))
        lienzo = QPixmap(matriz.size())
        matriz.render(lienzo)
        with mock.patch.object(corematrix, "curva_suave", wraps=corematrix.curva_suave) as curva:
            for _vez in range(5):
                self.reloj.pasar(0.03)
                matriz.advance(0.1)
                matriz.render(lienzo)
            self.assertEqual(curva.call_count, 0)
            matriz.set_cores(hilos(50.0, historia + (5.0,)))
            matriz.render(lienzo)
            self.assertEqual(curva.call_count, 8, "con la muestra nueva, dos por hilo")

    def test_la_de_cada_hilo_no_repinta_lo_fijo_en_cada_fotograma(self):
        """Celdas, nombres, curvas y estrellas se pintan una vez por muestra;
        en cada fotograma, solo el relleno de las barras."""
        from PySide6.QtGui import QPixmap

        from silux.ui.corematrix import CoreMatrix
        matriz = self.a_la_vista(CoreMatrix(self.paleta))
        hilos = lambda uso: [{"name": f"CPU {n}", "detail": "4.45 GHz", "detail_short": "4.45 GHz",
                              "usage": uso, "history": (1.0, 5.0, 3.0), "starred": n == 0}
                             for n in range(8)]
        matriz.set_cores(hilos(10.0))
        matriz.set_cores(hilos(90.0))
        lienzo = QPixmap(matriz.size())
        matriz.render(lienzo)
        with mock.patch.object(matriz, "_pintar_fondo", wraps=matriz._pintar_fondo) as fondo:
            for _vez in range(5):
                self.reloj.pasar(0.03)
                matriz.advance(0.1)
                matriz.render(lienzo)
            self.assertEqual(fondo.call_count, 0)
            matriz.set_cores(hilos(40.0))
            matriz.render(lienzo)
            self.assertEqual(fondo.call_count, 1, "con la muestra nueva, una vez")

    def test_the_heat_map_follows_each_threads_use(self):
        """Design A: no bar per thread; its cell is filled by how busy it is,
        so a busy thread's cell is brighter than an idle one's."""
        from PySide6.QtGui import QImage

        from silux.ui.corematrix import CoreMatrix
        matrix = self.a_la_vista(CoreMatrix(self.paleta))
        matrix.set_cores([{"name": f"CPU {n}", "detail": "", "detail_short": "",
                           "usage": 100.0 if n == 0 else 0.0, "history": (),
                           "starred": False} for n in range(2)])
        self.app.processEvents()
        image = matrix.grab().toImage().convertToFormat(QImage.Format.Format_RGB32)
        # The middle of each cell: no text, no curve, no bar ever there.
        busy = image.pixelColor(matrix.width() // 4, matrix.height() // 2)
        idle = image.pixelColor(matrix.width() * 3 // 4, matrix.height() // 2)
        self.assertNotEqual(busy.name(), idle.name())

    def test_between_samples_nothing_big_is_repainted(self):
        """Between two samples only what moves reaches the screen: with the
        heat map (design A), no bar slides, and the sixteen cells with their
        names and curves aren't painted again frame after frame."""
        from PySide6.QtCore import QEvent, QObject

        from silux.ui.corematrix import CoreMatrix
        matrix = self.a_la_vista(CoreMatrix(self.paleta))

        def threads(usage):
            return [{"name": f"CPU {n}", "detail": "4.45 GHz", "detail_short": "4.45 GHz",
                     "usage": usage, "history": (1.0, 5.0, 3.0), "starred": False}
                    for n in range(8)]

        matrix.set_cores(threads(10.0))
        self.app.processEvents()
        matrix.set_cores(threads(90.0))
        self.app.processEvents()

        class PaintedAreas(QObject):
            areas: list = []

            def eventFilter(self, watched, event):  # noqa: N802
                if event.type() == QEvent.Type.Paint and watched is matrix:
                    PaintedAreas.areas.append(sum(r.width() * r.height() for r in event.region()))
                return False

        painted = PaintedAreas()
        matrix.installEventFilter(painted)
        self.addCleanup(matrix.removeEventFilter, painted)
        for _frame in range(3):
            self.reloj.pasar(0.03)
            matrix.advance(0.1)
            self.app.processEvents()
        whole = matrix.width() * matrix.height()
        self.assertLess(max(PaintedAreas.areas, default=0), whole * 0.3)

    def test_si_pintar_el_fondo_falla_el_pintor_se_cierra(self):
        """Un pintor que se queda abierto sobre la imagen del fondo tumbaba
        el proceso dos tests después, con PySide6 6.11 y Python 3.10 (el CI):
        `Segmentation fault` lejos de lo que lo causó."""
        from silux.ui import corematrix
        from silux.ui.corematrix import CoreMatrix
        matriz = CoreMatrix(self.paleta)
        self.addCleanup(matriz.deleteLater)
        matriz.resize(300, 100)
        matriz.set_cores([{"name": "CPU 0", "detail": "", "detail_short": "", "usage": 5.0,
                           "history": (), "starred": False}])
        cerrados = []
        original = corematrix.QPainter.end

        def end(pintor):
            cerrados.append(pintor)
            return original(pintor)

        with mock.patch.object(matriz, "_pintar_fondo", side_effect=RuntimeError("al pintar")), \
                mock.patch.object(corematrix.QPainter, "end", end):
            with self.assertRaises(RuntimeError):
                matriz._fondo_al_dia()
        self.assertEqual(len(cerrados), 1)

    def test_la_de_memoria_no_repinta_su_leyenda_en_cada_fotograma(self):
        """La leyenda va debajo de la barra, dentro del mismo widget. Repintar
        el widget entero repintaba sus insignias en cada fotograma: casi cien
        por segundo en Inicio."""
        from PySide6.QtCore import QEvent, QObject

        from silux.ui.widgets import Badge, StackedBar
        barra = self.a_la_vista(StackedBar(self.paleta))
        barra.set_segments([render.Segment("apps", "Aplicaciones", 2.0, "accent"), render.Segment("free", "Libre", 8.0, "line")], 10.0)
        self.app.processEvents()

        class Contador(QObject):
            pintados = 0

            def eventFilter(self, objeto, evento):  # noqa: N802
                if evento.type() == QEvent.Type.Paint and isinstance(objeto, Badge):
                    Contador.pintados += 1
                return False

        contador = Contador()
        self.app.installEventFilter(contador)
        self.addCleanup(self.app.removeEventFilter, contador)
        barra.set_segments([render.Segment("apps", "Aplicaciones", 6.0, "accent"), render.Segment("free", "Libre", 4.0, "line")], 10.0)
        self.app.processEvents()
        Contador.pintados = 0
        for _vez in range(5):
            self.reloj.pasar(0.03)
            barra.advance(0.1)
            self.app.processEvents()
        self.assertEqual(Contador.pintados, 0)

    def test_parar_el_movimiento_la_pone_en_su_sitio(self):
        """Al congelar o apagar el ajuste, la ventana pide la fase 1: una barra
        a medio camino no se queda ahí hasta la muestra siguiente."""
        from silux.ui.widgets import StackedBar
        barra = self.a_la_vista(StackedBar(self.paleta))
        barra.set_segments([render.Segment("apps", "Aplicaciones", 2.0, "accent")], 10.0)
        barra.set_segments([render.Segment("apps", "Aplicaciones", 6.0, "accent")], 10.0)
        self.assertFalse(barra.advance(1.0))
        self.assertAlmostEqual(barra._largos["apps"].valor(), 0.6)


def lista_con(paleta, *nombres):
    from silux.ui.widgets import LevelList
    lista = LevelList(paleta)
    for nombre in nombres:
        lista.add(nombre)
    return lista


class TestLaVentana(unittest.TestCase):
    """La ventana entera, con el volcado del 5800X3D y su RX 9070 XT."""

    @classmethod
    def setUpClass(cls):
        from tests.test_equipos import EQUIPOS, foto
        cls.app = qt.app()
        cls.foto = foto(EQUIPOS / "5800x3d")[0]

    def setUp(self):
        self.reloj = con_reloj(self)

    def ventana(self, pagina):
        from silux.settings import Preferences
        from silux.ui.app import MainWindow
        ventana = MainWindow(dataclasses.replace(Preferences(), fluid_charts=True).normalized())
        self.addCleanup(ventana.deleteLater)
        ventana.resize(1440, 900)
        ventana.show()
        ventana.select_section(pagina)
        self.app.processEvents()
        return ventana

    def con_consumo(self, vatios):
        grafica = dataclasses.replace(self.foto.gpus[0], power_w=vatios)
        return dataclasses.replace(self.foto, gpus=(grafica,) + self.foto.gpus[1:])

    def barra_de_consumo(self, ventana):
        from silux.i18n import _
        return ventana.graphics_page._sections[0].now._rows[_("gpu.now.power")][1]

    def test_la_animacion_empieza_en_el_valor_actual_y_no_en_cero(self):
        from silux.ui.widgets import Deslizador
        ventana = self.ventana("Gráficos")
        tope = self.foto.gpus[0].power_cap_w
        self.assertTrue(tope, "el volcado tiene el tope de consumo")
        ventana._on_sample(self.con_consumo(tope * 0.30))
        barra = self.barra_de_consumo(ventana)
        self.assertAlmostEqual(barra.shown_fraction(), 0.30, places=3,
                               msg="la primera muestra, en su sitio y no desde cero")
        self.reloj.pasar(1.0)
        ventana._on_sample(self.con_consumo(tope * 0.60))
        self.assertIs(self.barra_de_consumo(ventana), barra, "la barra no se recrea")
        self.assertAlmostEqual(barra.shown_fraction(), 0.30, places=3)
        self.reloj.pasar(Deslizador.DURACION / 2)
        self.assertGreater(barra.shown_fraction(), 0.30)
        self.assertLess(barra.shown_fraction(), 0.60)
        self.reloj.pasar(Deslizador.DURACION / 2)
        self.assertAlmostEqual(barra.shown_fraction(), 0.60, places=3)

    def test_la_de_una_pagina_que_se_abre_despues_esta_en_su_sitio(self):
        """El dato llega con Inicio abierto; al abrir Gráficos, la barra ya
        está donde dice su cifra, sin subir desde cero."""
        ventana = self.ventana("Inicio")
        tope = self.foto.gpus[0].power_cap_w
        ventana._on_sample(self.con_consumo(tope * 0.30))
        self.reloj.pasar(1.0)
        ventana._on_sample(self.con_consumo(tope * 0.50))
        ventana.select_section("Gráficos")
        self.app.processEvents()
        self.assertAlmostEqual(self.barra_de_consumo(ventana).shown_fraction(), 0.50, places=3)

    def test_mientras_una_barra_se_mueve_va_al_ritmo_de_la_pantalla(self):
        from silux.ui.app import LATIDO_GRAFICAS_MS
        from silux.ui.widgets import Deslizador
        ventana = self.ventana("Gráficos")
        tope = self.foto.gpus[0].power_cap_w
        ventana._on_sample(self.con_consumo(tope * 0.30))
        self.reloj.pasar(1.0)
        ventana._on_sample(self.con_consumo(tope * 0.60))
        self.assertTrue(ventana._latido.isActive())
        self.assertLess(ventana._latido.interval(), LATIDO_GRAFICAS_MS)
        self.reloj.pasar(Deslizador.DURACION)
        ventana._avanzar_graficas()
        ventana._avanzar_graficas()
        self.assertEqual(ventana._latido.interval(), LATIDO_GRAFICAS_MS,
                         "quietas las barras, vuelve al ritmo de las gráficas")

    def test_once_nothing_moves_it_stops(self):
        """Charts where the next point goes and bars arrived: until the next
        sample every frame would be the same as the last one."""
        from silux.ui.widgets import Deslizador
        window = self.ventana("Gráficos")
        cap = self.foto.gpus[0].power_cap_w
        window._on_sample(self.con_consumo(cap * 0.30))
        self.reloj.pasar(1.0)
        window._on_sample(self.con_consumo(cap * 0.60))
        self.assertTrue(window._latido.isActive())
        self.reloj.pasar(Deslizador.DURACION)
        with mock.patch.object(window._desde_la_muestra, "elapsed", return_value=60_000):
            window._avanzar_graficas()
        self.assertFalse(window._latido.isActive())
        window._on_sample(self.con_consumo(cap * 0.40))
        self.assertTrue(window._latido.isActive(), "it starts again with the next sample")

    def test_a_page_opened_takes_up_the_glide_where_it_is(self):
        """Out of sight its charts kept their points, a step to the right
        each; opened halfway through the interval, they are halfway in."""
        window = self.ventana("Inicio")
        window._on_sample(self.foto)
        self.reloj.pasar(1.0)
        window._on_sample(later(self.foto))
        halfway = round(window._intervalo_real * 0.6)
        with mock.patch.object(window._desde_la_muestra, "elapsed", return_value=halfway):
            window.select_section("CPU")
        self.assertGreater(window.cpu_page.live.tile_usage.chart._phase, 0.5)

    def test_while_a_chart_glides_it_keeps_the_charts_pace(self):
        """A gliding chart is not a moving bar: it doesn't need the
        screen's pace."""
        from silux.ui.app import LATIDO_GRAFICAS_MS
        from silux.ui.widgets import Deslizador
        window = self.ventana("Gráficos")
        window._on_sample(self.foto)
        self.reloj.pasar(1.0)
        window._on_sample(self.foto)
        self.reloj.pasar(Deslizador.DURACION)
        with mock.patch.object(window._desde_la_muestra, "elapsed", return_value=300):
            window._avanzar_graficas()
        self.assertTrue(window._latido.isActive())
        self.assertEqual(window._latido.interval(), LATIDO_GRAFICAS_MS)

    def test_en_una_pagina_sin_nada_que_mover_no_late(self):
        """Placa base no tiene gráficas ni barras: latir treinta veces por
        segundo ahí era 1,8 puntos de un núcleo para nada."""
        ventana = self.ventana("Placa base")
        ventana._on_sample(self.foto)
        self.assertFalse(ventana._latido.isActive())
        ventana.select_section("Gráficos")
        ventana._on_sample(self.foto)
        self.assertTrue(ventana._latido.isActive(), "vuelve con la muestra siguiente")

    def test_sin_verse_no_late(self):
        """Minimizada o en otro escritorio no llega nada a la pantalla. Sin
        pantalla, Qt solo deja de exponer una ventana escondida."""
        ventana = self.ventana("Gráficos")
        ventana._on_sample(self.foto)
        self.assertTrue(ventana._latido.isActive())
        ventana.hide()
        self.app.processEvents()
        ventana._avanzar_graficas()
        self.assertFalse(ventana._latido.isActive())
        ventana._on_sample(self.foto)
        self.assertFalse(ventana._latido.isActive())
        ventana.show()
        self.app.processEvents()
        ventana._on_sample(self.foto)
        self.assertTrue(ventana._latido.isActive())

    def test_lo_que_se_mueve_se_busca_solo_en_la_pagina_abierta(self):
        """Recorrer los casi dos mil widgets de la ventana en cada muestreo
        eran 3 ms, dos tercios de lo que tarda en repartirse una foto."""
        from silux.ui.app import MainWindow
        ventana = self.ventana("Inicio")
        ventana._on_sample(self.foto)
        with mock.patch.object(MainWindow, "findChildren",
                               side_effect=AssertionError("recorre la ventana entera")):
            animables = ventana._graficas(solo_visibles=True)
        self.assertTrue(animables)
        pagina = ventana.stack.currentWidget()
        self.assertTrue(all(pagina.isAncestorOf(w) for w in animables))

    def test_el_espacio_lo_congela(self):
        ventana = self.ventana("Gráficos")
        ventana._on_sample(self.foto)
        self.assertTrue(ventana._latido.isActive())
        ventana.alternar_congelado()
        self.assertFalse(ventana._latido.isActive())


if __name__ == "__main__":
    unittest.main()
