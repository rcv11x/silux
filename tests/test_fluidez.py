"""El deslizamiento de las gráficas y el poder congelarlas.

Van juntos a propósito: cuanto más fluida se mueve una gráfica, más falta
hace poder pararla para leer un pico antes de que se vaya por la izquierda.
"""

import unittest

from PySide6.QtWidgets import QApplication

from silux.charts import Series
from silux.settings import Preferences
from silux.ui import theme
from silux.ui.widgets import Sparkline, glide_positions
from tests import muestras, qt


def _app():
    return qt.app()


class TestGlidePositions(unittest.TestCase):
    """A gliding curve is drawn at twenty positions a second or more, and
    at no more than that needs: each position is a drawing per sample."""

    def test_a_slow_curve_at_quarters_of_a_pixel(self):
        self.assertEqual(glide_positions(3.4), 4)

    def test_a_faster_one_at_fewer(self):
        self.assertEqual(glide_positions(10.8), 2)
        self.assertEqual(glide_positions(12.6), 2)

    def test_one_moving_twenty_pixels_a_second_at_whole_pixels(self):
        self.assertEqual(glide_positions(20.0), 1)
        self.assertEqual(glide_positions(29.8), 1)
        self.assertEqual(glide_positions(120.0), 1)

    def test_the_same_fraction_is_the_same_number(self):
        """Its image is found by it: in thirds, 4/3 - 1 is not 1/3."""
        from silux.ui.widgets import glide_offset
        step = 7.5      # three positions a pixel
        self.assertEqual(glide_positions(step), 3)
        first = glide_offset(1 / (3 * step), step)
        second = glide_offset(4 / (3 * step), step)
        self.assertEqual((first[0] - 1, first[1]), second)

    def test_a_whole_step_when_it_comes_and_nothing_at_rest(self):
        from silux.ui.widgets import glide_offset
        whole, fraction = glide_offset(0.0, 3.36)
        self.assertAlmostEqual(whole + fraction, 3.36, places=9)
        self.assertEqual(glide_offset(1.0, 3.36), (0, 0.0))


def gliding(test):
    """Smooth motion on, as the window sets it, for the length of a test."""
    from silux.ui.widgets import Glide
    test.addCleanup(setattr, Glide, "on", Glide.on)
    Glide.on = True


class TestDeslizamiento(unittest.TestCase):
    def setUp(self):
        gliding(self)
        self.grafica = Sparkline(theme.palette_for(_app(), "dark"))
        self.grafica.set_series(Series("prueba", "MHz"))
        for valor in (10.0, 20.0, 30.0):
            self.grafica.push(valor)

    def test_una_muestra_nueva_empieza_el_recorrido(self):
        """Al llegar el dato la línea está a un paso de su sitio."""
        self.assertEqual(self.grafica._phase, 0.0)

    def test_avanzar_la_lleva_a_su_sitio(self):
        self.grafica.advance(1.0)
        self.assertEqual(self.grafica._phase, 1.0)

    def test_no_se_pasa_ni_se_queda_corto(self):
        self.grafica.advance(4.0)
        self.assertEqual(self.grafica._phase, 1.0)
        self.grafica.push(40.0)
        self.grafica.advance(-2.0)
        self.assertEqual(self.grafica._phase, 0.0)

    def test_los_movimientos_imperceptibles_no_repintan(self):
        """Repainting without leaving the same position would be the same
        frame again."""
        self.grafica.resize(300, 40)
        self.grafica.advance(0.50)
        before = self.grafica._phase
        step = self.grafica._geometria()[1]
        self.grafica.advance(0.50 + 0.1 / (step * glide_positions(step)))
        self.assertEqual(self.grafica._phase, before)

    def test_deslizarse_no_rehace_la_curva(self):
        """La curva se calcula con cada muestra y se mueve en cada fotograma.
        Rehacerla treinta veces por segundo para correrla una décima de píxel
        era la mitad de lo que gastaba la ventana con el movimiento fluido."""
        from unittest import mock

        from PySide6.QtGui import QPixmap

        from silux.ui import widgets
        self.grafica.resize(300, 40)
        for valor in range(20):
            self.grafica.push(float(valor % 7))
        lienzo = QPixmap(300, 40)
        self.grafica.render(lienzo)
        with mock.patch.object(widgets, "curva_suave", wraps=widgets.curva_suave) as curva:
            for fase in (0.2, 0.4, 0.6, 0.8, 1.0):
                self.grafica.advance(fase)
                self.grafica.render(lienzo)
            self.assertEqual(curva.call_count, 0)
            self.grafica.push(3.0)
            self.grafica.render(lienzo)
            self.assertEqual(curva.call_count, 2, "con el dato nuevo, línea y área")

    def _glide(self, canvas):
        """A second of smooth motion at thirty frames."""
        for frame in range(1, 31):
            self.grafica.advance(frame / 30)
            self.grafica.render(canvas)

    def test_a_frame_does_not_trace_the_curve_again(self):
        """A frame costs the same however full the chart is: the curve is
        drawn once per sample and each frame only places it."""
        from unittest import mock

        from PySide6.QtGui import QPainter, QPixmap
        self.grafica.resize(300, 40)
        for value in range(90):
            self.grafica.push(float(value % 7))
        canvas = QPixmap(300, 40)
        self.grafica.render(canvas)
        traced = []
        draw_path = QPainter.drawPath

        def counted(painter, *args):
            traced.append(args)
            return draw_path(painter, *args)

        with mock.patch.object(QPainter, "drawPath", counted):
            self._glide(canvas)
        # One drawing per position it can sit at, and the resting one.
        step = self.grafica._geometria()[1]
        self.assertLessEqual(len(traced), glide_positions(step) + 1)

    def test_a_new_sample_draws_on_the_same_images(self):
        """A sample a second shouldn't allocate the chart's images again."""
        from unittest import mock

        from PySide6.QtGui import QPixmap

        from silux.ui import widgets
        self.grafica.resize(300, 40)
        canvas = QPixmap(300, 40)
        self._glide(canvas)
        self.grafica.push(5.0)
        with mock.patch.object(widgets, "QPixmap", wraps=QPixmap) as created:
            self._glide(canvas)
        self.assertEqual(created.call_count, 0)

    def test_dibujar_no_revienta_a_medio_recorrido(self):
        from PySide6.QtGui import QPixmap
        self.grafica.resize(200, 40)
        self.grafica.advance(0.4)
        lienzo = QPixmap(200, 40)
        self.grafica.render(lienzo)


class TestAjuste(unittest.TestCase):
    def test_on_by_default(self):
        """The marks that slide are what's first seen, and they cost nothing
        out of a click; the charts, about two points of a core."""
        self.assertTrue(Preferences().fluid_charts)

    def test_se_guarda_y_se_recupera(self):
        prefs = Preferences(fluid_charts=False).normalized()
        self.assertFalse(prefs.fluid_charts)

    def test_un_valor_raro_no_lo_rompe(self):
        self.assertIsInstance(
            Preferences(fluid_charts="sí").normalized().fluid_charts, bool)


class TestCongelado(unittest.TestCase):
    def _ventana(self):
        from silux.ui.app import MainWindow
        _app()
        theme.set_density("normal", "normal")
        return MainWindow(Preferences(font_scale="normal").normalized())

    def test_empieza_descongelada(self):
        self.assertFalse(self._ventana()._congelado)

    def test_el_espacio_alterna(self):
        ventana = self._ventana()
        ventana.alternar_congelado()
        self.assertTrue(ventana._congelado)
        ventana.alternar_congelado()
        self.assertFalse(ventana._congelado)

    def test_congelada_no_reparte_la_muestra(self):
        """Lo que se para es lo que se pinta, no lo que se recoge."""
        ventana = self._ventana()
        ventana.alternar_congelado()
        muestra = muestras.foto_real()
        repartidas = []
        ventana._distribute = lambda s: repartidas.append(s)
        ventana._on_sample(muestra)
        self.assertEqual(repartidas, [])
        self.assertIs(ventana._last_snapshot, muestra,
                      "el dato tiene que llegar igual: los máximos no se pierden")

    def test_al_soltar_se_pone_al_dia(self):
        ventana = self._ventana()
        ventana.alternar_congelado()
        ventana._on_sample(muestras.foto_real())
        repartidas = []
        ventana._distribute = lambda s: repartidas.append(s)
        ventana.alternar_congelado()
        self.assertEqual(len(repartidas), 1)


if __name__ == "__main__":
    unittest.main()


class TestRitmoReal(unittest.TestCase):
    """La animación tiene que durar lo que dura el muestreo, no lo que se pidió.

    Recorrer sysfs, hwmon y los discos lleva su rato, así que entre muestra y
    muestra pasa más de lo configurado. Animando contra el intervalo pedido,
    la línea llegaba al final y se quedaba parada esperando el dato: eso es lo
    que se veía como un tirón.
    """

    def _ventana(self, **kwargs):
        from silux.ui.app import MainWindow
        _app()
        theme.set_density("normal", "normal")
        return MainWindow(Preferences(font_scale="normal", **kwargs).normalized())

    def test_arranca_con_lo_configurado(self):
        ventana = self._ventana(interval_s=2.0)
        self.assertEqual(ventana._intervalo_real, 2000.0)

    def test_y_se_ajusta_a_lo_que_de_verdad_tarda(self):
        import time

        ventana = self._ventana()
        muestra = muestras.foto_real()
        ventana._on_sample(muestra)
        for _ in range(6):
            time.sleep(0.05)
            ventana._on_sample(muestra)
        self.assertLess(ventana._intervalo_real, 1000.0,
                        "no ha seguido al ritmo de verdad")

    def test_una_pausa_larga_no_descoloca_el_ritmo(self):
        """Suspender el equipo no puede dejar la animación en horas."""
        from unittest import mock

        ventana = self._ventana()
        antes = ventana._intervalo_real
        muestra = muestras.foto_real()
        ventana._on_sample(muestra)
        # Como si el equipo hubiera estado dormido dos minutos.
        with mock.patch.object(ventana._desde_la_muestra, "restart",
                               return_value=120_000):
            ventana._on_sample(muestra)
        self.assertEqual(ventana._intervalo_real, antes,
                         "un salto absurdo tiene que descartarse")


class TestElAtajoSeVe(unittest.TestCase):
    def test_la_barra_de_estado_lo_dice(self):
        """Un atajo que no aparece en ningún sitio no existe."""
        from silux.ui.app import MainWindow
        _app()
        theme.set_density("normal", "normal")
        ventana = MainWindow(Preferences(font_scale="normal").normalized())
        ventana._on_sample(muestras.foto_real())
        self.assertIn("espacio", ventana._status.full_text().lower())


class TestEscalaVertical(unittest.TestCase):
    """De aquí salía el tirón, y no del deslizamiento.

    Con 90 muestras en 300 píxeles la línea avanza 3,4 px por segundo: eso no
    se ve. Lo que se veía era la escala reajustándose de golpe cada vez que
    entraba un valor fuera de lo que había, aplastando la curva entera.
    """

    def _grafica(self, valores):
        from silux.ui.widgets import Sparkline
        g = Sparkline(theme.palette_for(_app(), "dark"))
        g.set_series(Series("prueba", "MHz"))
        g.resize(300, 40)
        for v in valores:
            g.push(v)
        return g

    def _pintar(self, g):
        from PySide6.QtGui import QPixmap
        g.render(QPixmap(300, 40))
        return g._escala

    def test_crecer_es_inmediato(self):
        """Encoger un dato para que quepa sería dibujarlo donde no está."""
        g = self._grafica([800.0] * 10)
        self._pintar(g)
        g.push(3400.0)
        _, techo = self._pintar(g)
        self.assertGreaterEqual(techo, 3400.0)

    def test_si_cabe_en_el_eje_que_hay_no_se_toca(self):
        """Lo que quita el tirón: el eje no se mueve por medio grado."""
        # Arranca con un eje holgado y se mueve dentro de él: lo que no puede
        # pasar es que el eje se reajuste por unas décimas.
        g = self._grafica([40.0, 56.0])
        primero = self._pintar(g)
        for v in (47.5, 48.2, 48.9, 47.1, 50.0):
            g.push(v)
            self.assertEqual(self._pintar(g), primero,
                             f"el eje se ha movido por {v}")

    def test_encoger_es_progresivo(self):
        g = self._grafica([800.0] * 5 + [3400.0])
        self._pintar(g)
        alto_con_pico = g._escala[1]
        # El pico tiene que salirse de la ventana de verdad: la gráfica guarda
        # noventa muestras, así que con veinte seguía dentro y la escala hacía
        # bien en no bajar.
        for _ in range(100):
            g.push(800.0)
        _, tras_una_pintada = self._pintar(g)
        self.assertLess(tras_una_pintada, alto_con_pico, "no ha empezado a bajar")
        self.assertGreater(tras_una_pintada, 1500.0, "ha bajado de golpe")

    def test_y_acaba_llegando(self):
        """Muestra a muestra, que es lo que pasa el tiempo. Repintar sin datos
        nuevos no lo mueve: con el movimiento fluido se repinta treinta veces
        por segundo, y la escala bajaba treinta veces más deprisa que sin él."""
        g = self._grafica([800.0] * 5 + [3400.0])
        self._pintar(g)
        for _ in range(100):
            g.push(800.0)
        for _ in range(80):
            g.push(800.0)
            self._pintar(g)
        self.assertLess(g._escala[1], 1000.0, "se ha quedado a medias")

    def test_repintar_sin_datos_no_mueve_la_escala(self):
        g = self._grafica([800.0] * 5 + [3400.0])
        self._pintar(g)
        for _ in range(100):
            g.push(800.0)
        tras_la_muestra = self._pintar(g)
        for _ in range(30):
            g.advance(0.5)
            self._pintar(g)
        self.assertEqual(self._pintar(g), tras_la_muestra)

    def test_ningun_valor_se_sale_de_la_escala(self):
        """Lo que se dibuja tiene que caber, siempre."""
        import random
        random.seed(11)
        g = self._grafica([800.0])
        for _ in range(60):
            g.push(random.choice([800.0, 800.0, 2600.0, 4400.0]))
            suelo, techo = self._pintar(g)
            actuales = list(g._values)
            self.assertLessEqual(max(actuales), techo)
            self.assertGreaterEqual(min(actuales), suelo)

    def test_al_limpiar_se_olvida_la_escala(self):
        g = self._grafica([800.0, 3400.0])
        self._pintar(g)
        g.clear()
        self.assertIsNone(g._escala)


class TestNoGapsWhileItGlides(unittest.TestCase):
    """The line moves left and never back, with no gap at either edge.

    A new point comes in from beyond the right edge over the interval and
    the oldest goes out by the left. While a chart fills, the step is set by
    its capacity: a new point never moves the others over.
    """

    WIDTH = 300
    PHASES = (0.0, 0.3, 0.7, 1.0)

    def setUp(self):
        gliding(self)

    def _chart(self, count):
        chart = Sparkline(theme.palette_for(_app(), "dark"))
        chart.set_series(Series("test", "MHz"))
        chart.resize(self.WIDTH, 40)
        for n in range(count):
            chart.push(40.0 + (n % 7))
        return chart

    def _xs(self, chart, phase):
        """Where each sample is painted at `phase`, as the chart paints it."""
        chart._phase = phase
        _rect, points, _values = chart._trazado()
        return [p.x() for p in points], chart._geometria()[1]

    def _how_far_one_moves(self, count):
        """How far a given sample moves when the next one comes in."""
        chart = self._chart(count)
        before, _step = self._xs(chart, 1.0)
        full = chart.points == chart.capacity + 1
        chart.push(999.0)
        after, _step = self._xs(chart, 0.0)
        # Full, the oldest goes out and every sample moves down one place.
        return after[5 - 1 if full else 5] - before[5]

    def test_full_it_doesnt_jump(self):
        self.assertAlmostEqual(self._how_far_one_moves(91), 0.0, places=6)

    def test_nor_while_it_fills(self):
        self.assertAlmostEqual(self._how_far_one_moves(50), 0.0, places=6)
        self.assertAlmostEqual(self._how_far_one_moves(12), 0.0, places=6)

    def test_the_step_doesnt_depend_on_how_many_there_are(self):
        _xs, with_few = self._xs(self._chart(12), 1.0)
        _xs, with_many = self._xs(self._chart(91), 1.0)
        self.assertAlmostEqual(with_few, with_many, places=6)

    def test_at_rest_the_newest_is_on_the_right_edge(self):
        xs, _step = self._xs(self._chart(91), 1.0)
        self.assertAlmostEqual(xs[-1], self.WIDTH - 0.5, places=6)

    def test_no_gap_at_the_right(self):
        """The curve reaches the right edge at every moment: the new point
        comes in from beyond it, instead of the curve sliding away first."""
        for count in (12, 91):
            chart = self._chart(count)
            for phase in self.PHASES:
                with self.subTest(points=count, phase=phase):
                    xs, _step = self._xs(chart, phase)
                    self.assertGreaterEqual(xs[-1], self.WIDTH - 0.5 - 1e-6)

    def test_no_gap_at_the_left(self):
        """The oldest point goes out by there as it glides."""
        chart = self._chart(91)
        for phase in self.PHASES:
            with self.subTest(phase=phase):
                xs, _step = self._xs(chart, phase)
                self.assertLessEqual(xs[0], 0.5 + 1e-6)

    def test_it_fills_from_the_right(self):
        xs, _step = self._xs(self._chart(10), 1.0)
        self.assertGreater(xs[0], self.WIDTH / 2)

    def test_without_smooth_motion_a_new_point_is_in_its_place(self):
        from silux.ui.widgets import Glide
        Glide.on = False
        chart = self._chart(12)
        self.assertEqual(chart._phase, 1.0)
        xs, _step = self._xs(chart, chart._phase)
        self.assertAlmostEqual(xs[-1], self.WIDTH - 0.5, places=6)


class TestTheDotAtTheEnd(unittest.TestCase):
    """Where the line ends: on the newest point at rest, and on the curve
    where it crosses the right edge while the newest comes in."""

    def test_on_a_straight_piece_it_is_on_the_line(self):
        from PySide6.QtCore import QPointF

        from silux.ui.widgets import curve_height_at
        points = [QPointF(0, 10), QPointF(10, 20), QPointF(20, 30), QPointF(30, 40)]
        self.assertAlmostEqual(curve_height_at(points, 15.0), 25.0, places=3)

    def test_between_two_equal_readings_it_stays_level(self):
        from PySide6.QtCore import QPointF

        from silux.ui.widgets import curve_height_at
        points = [QPointF(0, 5), QPointF(10, 20), QPointF(20, 20), QPointF(30, 2)]
        self.assertAlmostEqual(curve_height_at(points, 14.0), 20.0, places=3)


class TestPicoDeLaGrafica(unittest.TestCase):
    """La marca del punto más alto del tramo visible.

    Se veía que la temperatura había subido, pero no a cuánto llegó ni cuándo:
    había que estar mirando en ese momento o pasar el ratón a ciegas.
    """

    @classmethod
    def setUpClass(cls):
        from PySide6.QtWidgets import QApplication
        cls.app = qt.app()

    def _grafica(self, valores):
        from silux.ui import theme
        from silux.ui.widgets import Sparkline

        g = Sparkline(theme.DARK)
        g.set_series(Series("prueba", "MHz"))
        g.resize(300, 40)
        for v in valores:
            g.push(v)
        return g

    def _pintar(self, grafica) -> None:
        from PySide6.QtGui import QPixmap

        grafica.render(QPixmap(300, 40))

    def test_una_curva_con_pico_lo_marca(self):
        pico = [10, 12, 11, 90, 13, 12, 11, 10]
        g = self._grafica(pico)
        self.assertEqual(g._indice_del_pico(), 3)

    def test_el_ultimo_punto_no_se_marca_dos_veces(self):
        """Ya lleva el suyo, y dos círculos juntos se leen como un error."""
        g = self._grafica([10, 12, 11, 13, 12, 14, 20, 90])
        self.assertIsNone(g._indice_del_pico())

    def test_una_linea_plana_no_tiene_pico(self):
        """Una arruga de medio grado en una recta no es un pico: marcarla
        sugiere que pasó algo."""
        g = self._grafica([50.0, 50.1, 50.0, 50.1, 50.0, 50.1, 50.0, 50.0])
        self.assertIsNone(g._indice_del_pico())

    def test_con_pocas_muestras_no_se_marca_nada(self):
        """Al arrancar, cualquier subida es «el máximo hasta ahora»."""
        g = self._grafica([10, 40, 20])
        self.assertIsNone(g._indice_del_pico())

    def test_pintar_con_pico_no_revienta(self):
        self._pintar(self._grafica([10, 12, 11, 90, 13, 12, 11, 10]))

    def test_el_pico_en_el_borde_no_saca_la_cifra_del_cuadro(self):
        """Pegado al borde derecho, la etiqueta se pintaba media fuera."""
        from silux import render

        g = self._grafica([10, 11, 12, 13, 14, 90, 12])
        g.set_formatter(render.percent, 1.0)
        self._pintar(g)
