"""Home's graphics card says how much of its video memory is taken, with the
name and the figures Graphics gives it, and only when the driver gives both.

The cases, on every dump: a card with both; an integrated AMD, whose memory is
the RAM kept for it, read like any other; an integrated Intel, with none of
its own; an Arc and nouveau, whose drivers don't say how much is in use; a
card asleep; no driver; a virtual machine's; several, the one that works.
"""

import dataclasses
import unittest

from silux import render
from silux.i18n import _
from silux.ui import theme
from silux.ui.memory_bar import MemoryBar
from tests import geometry, pantalla, qt
from tests.per_dump import per_dump
from tests.test_equipos import EQUIPOS, shared_snapshot, volcados
from tests.test_home_guides import Paints


# Read and not shown, for want of room: with neither its usage nor its power,
# the card has a temperature and no chart, one line where the bar needs two
# (docs/pendientes.md).
NO_ROOM = {"ryzen5-2500u"}


def _bar(gpu, room=(230, 57)) -> MemoryBar:
    bar = MemoryBar(theme.palette_for(qt.app(), "dark"))
    bar.resize(*room)
    bar.set_gpu(gpu)
    return bar


def _with_memory(gpu, **changes):
    return dataclasses.replace(gpu, memory=dataclasses.replace(gpu.memory, **changes))


class _Themed(unittest.TestCase):
    """With the style sheet the window has: without it the figures are no
    taller than their names, and there is no room beside them."""

    def setUp(self):
        self.addCleanup(qt.reset_theme)
        theme.apply(qt.app(), "dark", "normal")


class TestEveryDump(_Themed):
    def _only_what_was_read(self, folder):
        snapshot = shared_snapshot(folder)
        with pantalla.Ventana(snapshot) as window:
            window.resize(1366, 768)
            geometry.settle(qt.app(), 6)
            home = window.home_page
            bar = home.video_memory
            memory = snapshot.gpus[snapshot.working_gpu].memory if snapshot.gpus else None
            read = memory is not None and memory.total_bytes and memory.used_bytes is not None
            self.assertEqual(bar.isVisibleTo(window), bool(read) and folder.name not in NO_ROOM)
            if read:
                self.assertEqual(bar._figure, f"{render.size(memory.used_bytes)} de "
                                              f"{render.size(memory.total_bytes)}")
                self.assertAlmostEqual(bar._share, memory.used_bytes / memory.total_bytes)


per_dump(TestEveryDump, "only_what_was_read", TestEveryDump._only_what_was_read)


class TestTheBar(unittest.TestCase):
    def setUp(self):
        qt.app()
        self.gpu = shared_snapshot(EQUIPOS / "5800x3d").gpus[0]

    def test_the_name_graphics_gives_it(self):
        with pantalla.Ventana(shared_snapshot(EQUIPOS / "custom-apu-0405")) as window:
            window.select_section("nav.graphics")
            self.assertIn(_("gpu.now.vram"), pantalla.textos_de(window.graphics_page))

    def test_no_bar_without_one_of_the_two(self):
        for changes in ({"used_bytes": None}, {"total_bytes": None}, {"total_bytes": 0}):
            self.assertFalse(_bar(_with_memory(self.gpu, **changes)).has_data())
        self.assertFalse(_bar(None).has_data())

    def test_nothing_in_use_is_a_figure(self):
        bar = _bar(_with_memory(self.gpu, used_bytes=0))
        self.assertTrue(bar.has_data())
        self.assertEqual(bar._share, 0.0)

    def test_an_integrated_ones_is_said_to_be_ram(self):
        apu = shared_snapshot(EQUIPOS / "ryzen-ai-max-395").gpus[0]
        self.assertTrue(apu.integrated)
        self.assertEqual(_bar(apu).toolTip(), _("home.vram.integrated.tip"))
        self.assertNotEqual(_bar(self.gpu).toolTip(), _("home.vram.integrated.tip"))

    def test_a_digit_more_doesnt_take_it_away(self):
        """Its least room is the widest it can say, whatever it says now."""
        few = _bar(_with_memory(self.gpu, used_bytes=1024**2))
        many = _bar(_with_memory(self.gpu, used_bytes=1023 * 1024**2 + 900 * 1024))
        self.assertEqual(few._widest, many._widest)

    def test_repainted_only_when_it_changes(self):
        bar = _bar(self.gpu)
        bar.show()
        qt.app().processEvents()
        paints = Paints(bar)
        for used, times in ((self.gpu.memory.used_bytes, 0), (5 * 1024**3, 1), (5 * 1024**3, 1)):
            bar.set_gpu(_with_memory(self.gpu, used_bytes=used))
            qt.app().processEvents()
            self.assertEqual(paints.count, times)
        qt.close_and_delete(bar)

    def test_dumps_with_every_case(self):
        """So that the rule doesn't quietly stop finding any."""
        cases = {"card": 0, "integrated": 0, "no use": 0, "no memory": 0}
        for folder in volcados():
            for gpu in shared_snapshot(folder).gpus:
                memory = gpu.memory
                if memory.total_bytes and memory.used_bytes is not None:
                    cases["integrated" if gpu.integrated else "card"] += 1
                else:
                    cases["no use" if memory.total_bytes else "no memory"] += 1
        self.assertTrue(all(cases.values()), cases)


class TestOnTheCard(_Themed):
    def test_beside_the_figures_and_never_over_them(self):
        seen = set()
        with pantalla.Ventana(shared_snapshot(EQUIPOS / "ryzen5-5600g-rx5500xt")) as window:
            home = window.home_page
            card, bar = home.gpu, home.video_memory
            for size in ((640, 700), (900, 680), (1020, 720), (1366, 768), (1920, 1080)):
                window.resize(*size)
                geometry.settle(qt.app(), 6)
                seen.add(bar.isVisibleTo(card))
                if bar.isVisibleTo(card):
                    place = bar.geometry()
                    self.assertGreater(place.left(), card.nombre.x() + card.nombre.reserved_width)
                    self.assertGreaterEqual(place.top(), card.nombre.y())
                    self.assertLess(place.bottom(), card.grafica.y())
                    self.assertLess(place.right(), card.width())
        self.assertIn(True, seen)

    def test_it_goes_and_the_card_stays_as_it_was(self):
        snapshot = shared_snapshot(EQUIPOS / "5800x3d")
        without = dataclasses.replace(
            snapshot, first_reading=False, monotonic_ns=snapshot.monotonic_ns + 10**9,
            gpus=tuple(_with_memory(gpu, used_bytes=None) for gpu in snapshot.gpus))
        with pantalla.Ventana(snapshot) as window:
            window.resize(1366, 768)
            geometry.settle(qt.app(), 6)
            home = window.home_page
            self.assertTrue(home.video_memory.isVisibleTo(window))
            before = (home.gpu.geometry(), home.gpu.grafica.geometry())
            window._on_sample(without)
            geometry.settle(qt.app(), 6)
            self.assertFalse(home.video_memory.isVisibleTo(window))
            self.assertEqual(before, (home.gpu.geometry(), home.gpu.grafica.geometry()))


if __name__ == "__main__":
    unittest.main()
