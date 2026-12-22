"""Home is laid out once: what the second reading brings has its room from the
first. A second after opening it the row under the charts went from two
columns to one, and everything moved: the drives' and the network's rates come
with the second reading and asked for their width only then.

And its line on the drives: the space that isn't mounted is said, as Storage
says it. «392 GB libres · 4.5 TB en 3 unidades» read as 4 TB taken, where
they weren't mounted.

The cases: every dump; swap partitions and ZFS, in use though not mounted;
nothing mounted; everything mounted; one drive and several; no rates.
"""

import unittest

from silux import render, volcado
from silux.collector import Collector
from tests import geometry, qt
from tests.interval import fake_clock, next_snapshot
from tests.per_dump import per_dump
from tests.test_equipos import EQUIPOS, shared_snapshot, volcados

# The size of a window nobody has touched, and a laptop's screen.
WINDOWS = ((900, 680), (1366, 768))


def _first_and_second(folder):
    with volcado.mounted(folder), fake_clock() as clock:
        collector = Collector()
        try:
            return collector.snapshot(), next_snapshot(collector, clock)
        finally:
            collector.close()


def _window(test, width: int, height: int):
    from silux.settings import Preferences
    from silux.ui import theme
    from silux.ui.app import MainWindow

    app = qt.app()
    test.addCleanup(qt.reset_theme)
    preferences = Preferences(window_width=width, window_height=height).normalized()
    theme.apply(app, "dark", "normal", theme.letter_size("auto", width, height))
    window = MainWindow(preferences)
    window.resize(width, height)
    window.show()
    return window


class TestTheSecondReadingMovesNothing(unittest.TestCase):

    def _stays(self, folder):
        first, second = _first_and_second(folder)
        self.assertTrue(first.first_reading)
        for width, height in WINDOWS:
            with self.subTest(window=f"{width}x{height}"):
                window = _window(self, width, height)
                home = window.home_page
                cards = (home.cpu, home.gpu, home.memoria, home.discos, home.red)

                def places():
                    geometry.settle(qt.app(), 6)
                    return [(card.isVisibleTo(home), card.x(), card.y(), card.width(),
                             card.height()) for card in cards]
                window._on_sample(first)
                before = places()
                charts = [card.grafica.isVisibleTo(home) for card in cards
                          if card.grafica is not None]
                window._on_sample(second)
                after = places()
                # The columns, always; as wide to the pixel too, unless the
                # page came to fit whole without a chart and lost its side bar.
                self.assertEqual([(shown, x > 0) for shown, x, _y, _w, _h in before],
                                 [(shown, x > 0) for shown, x, _y, _w, _h in after])
                bar = home.verticalScrollBar().sizeHint().width()
                for (_s, x, _y, w, _h), (_s2, x2, _y2, w2, _h2) in zip(before, after):
                    self.assertLessEqual(max(abs(x - x2), abs(w - w2)), bar)
                # And the heights, unless a chart that gets no point goes
                # (`keep_the_chart`): its room was kept for the reading that
                # didn't come.
                if charts == [card.grafica.isVisibleTo(home) for card in cards
                              if card.grafica is not None]:
                    self.assertEqual(before, after)
                qt.close_and_delete(window)


per_dump(TestTheSecondReadingMovesNothing, "it_stays", TestTheSecondReadingMovesNothing._stays)


class TestTheSpaceNotMounted(unittest.TestCase):

    def _says_what_storage_says(self, folder):
        snapshot = shared_snapshot(folder)
                # The processor's goes only here: a dump's /proc/stat stands
                # still. The graphics card's, only where its usage was on its
                # way and its driver doesn't give it: not where it was known
                # from the first to wait for permissions.
                if first.gpus and charts[1] != home.gpu.grafica.isVisibleTo(home):
                    self.assertIsNone(
                        first.permission_note(f"gpus.{first.working_gpu}.usage"))
        if not snapshot.disks:
            return
        window = _window(self, 505, 700)
        self.addCleanup(qt.close_and_delete, window)
        window._on_sample(snapshot)
        geometry.settle(qt.app())
        line = window.home_page.discos.detalle
        text = line.text() or window.home_page.discos.nombre.text()
        window.select_section("Almacenamiento")
        geometry.settle(qt.app())
        storage = {segment.key: segment.value
                   for segment in window.storage_page._segmentos(snapshot.disks)}
        window.select_section("Inicio")
        geometry.settle(qt.app())
        free = sum(p.free_bytes or 0 for d in snapshot.disks for p in d.mounted_partitions)
        mounted = any(d.mounted_partitions for d in snapshot.disks)
        unmounted = storage.get("unmounted", 0)
        if not mounted:
            self.assertTrue(text.startswith("Ninguna partición montada · "), text)
            self.assertNotIn("sin montar", text)
        else:
            self.assertEqual(storage["free"], free)
            self.assertTrue(text.startswith(f"{render.decimal_size(free)} libres · "), text)
            self.assertEqual(f" · {render.decimal_size(unmounted)} sin montar · " in text,
                             bool(unmounted), text)
            self.assertEqual("sin montar" in text, bool(unmounted), text)
        # Whole at the narrowest window: on as many lines as it takes.
        if line.isVisibleTo(window.home_page):
            self.assertGreaterEqual(line.height(), line.heightForWidth(line.width()))
            self.assertLessEqual(line.width(), window.home_page.discos.width())

    def test_as_many_as_there_are(self):
        """So that the rule doesn't quietly stop finding any."""
        said = [folder.name for folder in volcados()
                for snapshot in (shared_snapshot(folder),)
                if any(d.mounted_partitions for d in snapshot.disks)
                and render.space(snapshot.disks, snapshot.system.swaps)[-1]]
        self.assertGreaterEqual(len(said), 38)

    def test_a_swap_partition_and_zfs_are_in_use(self):
        with_swap = 0
        for folder in volcados():
            snapshot = shared_snapshot(folder)
            if not any(d.mounted_partitions for d in snapshot.disks):
                continue
            _used, _free, _reserved, swap, unmounted = render.space(
                snapshot.disks, snapshot.system.swaps)
            if (swap or render.in_zfs_pool(snapshot.disks)) and not unmounted:
                with_swap += 1
        self.assertGreater(with_swap, 0)


per_dump(TestTheSpaceNotMounted, "as_storage_says_it",
         TestTheSpaceNotMounted._says_what_storage_says)


if __name__ == "__main__":
    unittest.main()
