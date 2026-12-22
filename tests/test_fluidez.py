"""El deslizamiento de las gráficas y el poder congelarlas.

Van juntos a propósito: cuanto más fluida se mueve una gráfica, más falta
hace poder pararla para leer un pico antes de que se vaya por la izquierda.
"""

import unittest

from PySide6.QtWidgets import QApplication

from silux.charts import Series
from silux.settings import Preferences
from silux.ui import theme
from silux.ui.widgets import Sparkline, glide_offset
from tests import muestras, qt

SERIES = Series("test", "MHz")


def _app():
    return qt.app()


class TestGlideOffset(unittest.TestCase):
    """A gliding curve moves a whole pixel at a time: one image a sample,
    and a new frame only when it reaches another pixel."""

    def test_the_fraction_stays_through_the_sample(self):
        for step in (3.4, 7.5, 12.6, 29.8):
            fractions = {glide_offset(frame / 30, step)[1] for frame in range(30)}
            self.assertEqual(len(fractions), 1, step)

    def test_as_many_places_as_whole_pixels(self):
        step = 7.5
        places = {glide_offset(frame / 240, step) for frame in range(240)}
        self.assertLessEqual(len(places), round(step) + 1)

    def test_a_whole_step_when_it_comes_and_nothing_at_rest(self):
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
        for value in (10.0, 20.0, 30.0):
            self.grafica.add(SERIES, value)

    def test_una_muestra_nueva_empieza_el_recorrido(self):
        """Al llegar el dato la línea está a un paso de su sitio."""
        self.assertEqual(self.grafica._phase, 0.0)

    def test_avanzar_la_lleva_a_su_sitio(self):
        self.grafica.advance(1.0)
        self.assertEqual(self.grafica._phase, 1.0)

    def test_no_se_pasa_ni_se_queda_corto(self):
        self.grafica.advance(4.0)
        self.assertEqual(self.grafica._phase, 1.0)
        self.grafica.add(SERIES,40.0)
        self.grafica.advance(-2.0)
        self.assertEqual(self.grafica._phase, 0.0)

    def test_los_movimientos_imperceptibles_no_repintan(self):
        """Repainting without leaving the same position would be the same
        frame again."""
        self.grafica.resize(300, 40)
        self.grafica.advance(0.50)
        before = self.grafica._phase
        step = self.grafica._geometria()[1]
        self.grafica.advance(0.50 + 0.1 / step)
        self.assertEqual(self.grafica._phase, before)

    def test_a_second_repaints_once_a_pixel(self):
        """At 2560 px a chart slid seven pixels a second and repainted
        thirty times: each repaint was a quarter of a pixel."""
        from unittest import mock
        self.grafica.resize(300, 40)
        step = self.grafica._geometria()[1]
        with mock.patch.object(self.grafica, "update") as repaint:
            for frame in range(1, 31):
                self.grafica.advance(frame / 30)
        self.assertLessEqual(repaint.call_count, round(step) + 1)

    def test_deslizarse_no_rehace_la_curva(self):
        """La curva se calcula con cada muestra y se mueve en cada fotograma.
        Rehacerla treinta veces por segundo para correrla una décima de píxel
        era la mitad de lo que gastaba la ventana con el movimiento fluido."""
        from unittest import mock

        from PySide6.QtGui import QPixmap

        from silux.ui import widgets
        self.grafica.resize(300, 40)
        for valor in range(20):
            self.grafica.add(SERIES,float(valor % 7))
        lienzo = QPixmap(300, 40)
        self.grafica.render(lienzo)
        with mock.patch.object(widgets, "curva_suave", wraps=widgets.curva_suave) as curva:
            for fase in (0.2, 0.4, 0.6, 0.8, 1.0):
                self.grafica.advance(fase)
                self.grafica.render(lienzo)
            self.assertEqual(curva.call_count, 0)
            self.grafica.add(SERIES,3.0)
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
            self.grafica.add(SERIES,float(value % 7))
        canvas = QPixmap(300, 40)
        self.grafica.render(canvas)
        traced = []
        draw_path = QPainter.drawPath

        def counted(painter, *args):
            traced.append(args)
            return draw_path(painter, *args)

        with mock.patch.object(QPainter, "drawPath", counted):
            self._glide(canvas)
        # One drawing while it glides, and the resting one.
        self.assertLessEqual(len(traced), 2)

    def test_a_new_sample_draws_on_the_same_images(self):
        """A sample a second shouldn't allocate the chart's images again."""
        from unittest import mock

        from PySide6.QtGui import QPixmap

        from silux.ui import widgets
        self.grafica.resize(300, 40)
        canvas = QPixmap(300, 40)
        self._glide(canvas)
        self.grafica.add(SERIES,5.0)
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
        self.assertIs(ventana._last_snapshot, muestra)

    def test_frozen_the_maximums_and_the_recording_go_on(self):
        """A peak while someone reads the frozen window was never seen, and
        the CSV being recorded had a hole that nothing told of."""
        import dataclasses
        import os
        import tempfile

        from silux.model import SensorKind
        from silux.registro import SensorLog
        from tests.test_equipos import EQUIPOS, shared_snapshot

        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        for section in ("Sensores", "Inicio"):
            with self.subTest(section=section):
                window = self._ventana()
                self.addCleanup(qt.close_and_delete, window)
                window.resize(1280, 800)
                window.show()
                window.select_section(section)
                page = window.monitor_page
                log = SensorLog(os.path.join(folder.name, f"{section}.csv"))
                self.addCleanup(log.close)
                page._registro, page._pendiente_abrir = log, True
                photo = shared_snapshot(EQUIPOS / "5800x3d")
                window._on_sample(photo)
                # The processor's: a board chip's lone peak is left out.
                sensor = next(s for s in photo.sensors
                              if s.kind is SensorKind.TEMPERATURE and s.device_key == "cpu")
                peak = dataclasses.replace(photo, sensors=tuple(
                    dataclasses.replace(s, value=s.value + 30) if s.key == sensor.key else s
                    for s in photo.sensors))
                _app().processEvents()

                window.alternar_congelado()
                tree = page.tree.grab().toImage()
                after = dataclasses.replace(photo)
                for sample in (peak, after):
                    window._on_sample(sample)
                _app().processEvents()
                self.assertEqual(log.rows, 3)
                extremes = page._tracker.get(sensor.key)
                self.assertEqual((extremes.maximum, extremes.samples), (sensor.value + 30, 3))
                # What is being looked at hasn't moved.
                self.assertEqual(page.tree.grab().toImage(), tree)

                # Let go, the last sample isn't counted again.
                window.alternar_congelado()
                self.assertEqual((log.rows, page._tracker.get(sensor.key).samples), (3, 3))

    def test_frozen_a_failure_to_record_doesnt_stop_the_samples(self):
        from unittest import mock

        window = self._ventana()
        self.addCleanup(qt.close_and_delete, window)
        window.alternar_congelado()
        with mock.patch.object(window.monitor_page, "record", side_effect=ValueError("x")), \
                mock.patch.object(window.failures, "caught") as caught:
            window._on_sample(muestras.foto_real())
        caught.assert_called_once()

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


class TestVerticalScale(unittest.TestCase):
    """The jerk came from here, not from the glide.

    With 90 samples in 300 pixels the line moves 3.4 px a second: that can't
    be seen. What was seen was the scale readjusting at once each time a
    value outside it came in, squashing the whole curve.
    """

    def _chart(self, values):
        chart = Sparkline(theme.palette_for(_app(), "dark"))
        chart.resize(300, 40)
        for value in values:
            chart.add(SERIES, value)
        return chart

    def _paint(self, chart):
        from PySide6.QtGui import QPixmap
        chart.render(QPixmap(300, 40))
        return chart._escala

    def test_growing_is_at_once(self):
        """Shrinking a datum to fit would draw it where it isn't."""
        chart = self._chart([800.0] * 10)
        self._paint(chart)
        chart.add(SERIES, 3400.0)
        _floor, ceiling = self._paint(chart)
        self.assertGreaterEqual(ceiling, 3400.0)

    def test_if_it_fits_in_the_axis_it_has_the_axis_stays(self):
        """What takes the jerk away: the axis doesn't move by half a degree."""
        # It starts with a roomy axis and moves inside it: what can't happen
        # is the axis readjusting by a few tenths.
        chart = self._chart([40.0, 56.0])
        first = self._paint(chart)
        for value in (47.5, 48.2, 48.9, 47.1, 50.0):
            chart.add(SERIES, value)
            self.assertEqual(self._paint(chart), first, f"the axis moved for {value}")

    def test_shrinking_is_gradual(self):
        chart = self._chart([800.0] * 5 + [3400.0])
        self._paint(chart)
        top_with_peak = chart._escala[1]
        # The peak has to really leave the window: the chart keeps ninety
        # samples, so with twenty it was still in and the scale was right
        # not to come down.
        for _sample in range(100):
            chart.add(SERIES, 800.0)
        _floor, after_one_paint = self._paint(chart)
        self.assertLess(after_one_paint, top_with_peak, "it hasn't started to come down")
        self.assertGreater(after_one_paint, 1500.0, "it came down at once")

    def test_and_it_gets_there(self):
        """Sample by sample, which is what time passing is. Repainting with no
        new data doesn't move it: with smooth motion it repaints thirty times
        a second, and the scale came down thirty times faster than without."""
        chart = self._chart([800.0] * 5 + [3400.0])
        self._paint(chart)
        for _sample in range(100):
            chart.add(SERIES, 800.0)
        for _sample in range(80):
            chart.add(SERIES, 800.0)
            self._paint(chart)
        self.assertLess(chart._escala[1], 1000.0, "it stopped halfway")

    def test_repainting_without_data_doesnt_move_the_scale(self):
        chart = self._chart([800.0] * 5 + [3400.0])
        self._paint(chart)
        for _sample in range(100):
            chart.add(SERIES, 800.0)
        after_the_sample = self._paint(chart)
        for _frame in range(30):
            chart.advance(0.5)
            self._paint(chart)
        self.assertEqual(self._paint(chart), after_the_sample)

    def test_no_value_leaves_the_scale(self):
        """What is drawn has to fit, always."""
        import random
        random.seed(11)
        chart = self._chart([800.0])
        for _sample in range(60):
            chart.add(SERIES, random.choice([800.0, 800.0, 2600.0, 4400.0]))
            floor, ceiling = self._paint(chart)
            self.assertLessEqual(max(chart._values), ceiling)
            self.assertGreaterEqual(min(chart._values), floor)

    def test_another_series_forgets_the_scale(self):
        chart = self._chart([800.0, 3400.0])
        self._paint(chart)
        chart.add(Series("other", "MHz"), 5.0)
        self.assertIsNone(chart._escala)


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
        chart.resize(self.WIDTH, 40)
        for n in range(count):
            chart.add(SERIES, 40.0 + (n % 7))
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
        chart.add(SERIES, 999.0)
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

    def test_at_the_edge_it_looks_only_at_the_last_pieces(self):
        """It runs at every frame of every chart, and the edge is always in
        the last piece: a full chart's ninety points are not walked."""
        from PySide6.QtCore import QPointF

        from silux.ui.widgets import curve_height_at

        class Counted(QPointF):
            reads = 0

            def x(self):
                Counted.reads += 1
                return super().x()

        points = [Counted(i * 10.0, 20.0 + (i % 3)) for i in range(91)]
        curve_height_at(points, points[-1].x() - 4.0)
        self.assertLess(Counted.reads, 20)

    def test_from_the_end_it_finds_the_same_piece(self):
        from PySide6.QtCore import QPointF

        from silux.ui.widgets import curve_height_at
        points = [QPointF(0, 10), QPointF(10, 20), QPointF(20, 30), QPointF(30, 40)]
        for x, height in ((-5.0, 10.0), (0.0, 10.0), (10.0, 20.0), (25.0, 35.0),
                          (30.0, 40.0), (35.0, 40.0)):
            self.assertAlmostEqual(curve_height_at(points, x), height, places=3, msg=x)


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

        chart = Sparkline(theme.DARK)
        chart.resize(300, 40)
        for value in valores:
            chart.add(SERIES, value)
        return chart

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

    def _chart_of(self, series, values, limits=None):
        chart = Sparkline(theme.DARK)
        chart.resize(300, 40)
        for value in values:
            chart.add(series, value, limits=limits)
        return chart

    def test_a_small_rise_on_a_fixed_axis_is_no_peak(self):
        """At 1 % of use, 0.5 to 1 % is half again, but on a 0-100 axis it
        hardly rises."""
        g = self._chart_of(Series("usage", "%"), (0.5, 0.6, 0.5, 1.0, 0.5, 0.6, 0.5, 0.5),
                           limits=(0.0, 100.0))
        self.assertIsNone(g._indice_del_pico())

    def test_noise_on_an_automatic_axis_is_no_peak(self):
        """An automatic axis fits its points, so noise fills the height: a
        rise is weighed against its unit's least span."""
        g = self._chart_of(Series("power", "W"), (1.0, 1.2, 1.0, 2.0, 1.1, 1.0, 1.2, 1.0))
        self.assertIsNone(g._indice_del_pico())

    def test_a_real_rise_on_an_automatic_axis_is_a_peak(self):
        g = self._chart_of(Series("temp", "°C"),
                           (40.0, 40.0, 41.0, 55.0, 41.0, 40.0, 40.0, 40.0))
        self.assertEqual(g._indice_del_pico(), 3)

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
