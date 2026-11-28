"""A card with no monitor plugged in, or no graphics library to ask, says
so in a sentence: «Ningún monitor conectado» came as a table row with five
dashes after it, on a GeForce kept for a virtual machine."""

import unittest

from silux.i18n import _
from tests import pantalla, qt
from tests.test_equipos import EQUIPOS, shared_snapshot


def _section(snapshot, index):
    from silux.ui.pages.graphics import GpuSection
    window = pantalla.Ventana(snapshot)
    opened = window.__enter__()
    opened.select_section("Gráficos")
    qt.app().processEvents()
    return window, opened.stack.currentWidget().findChildren(GpuSection)[index]


class TestNoMonitor(unittest.TestCase):

    def setUp(self):
        qt.app()
        snapshot = shared_snapshot(EQUIPOS / "i7-6700k")
        index = next(i for i, g in enumerate(snapshot.gpus) if g.vendor == "NVIDIA")
        self.assertFalse([d for d in snapshot.gpus[index].displays if d.connected])
        self.window, self.section = _section(snapshot, index)
        self.addCleanup(self.window.__exit__, None, None, None)

    def test_a_sentence_and_no_table(self):
        self.assertFalse(self.section.displays.isVisibleTo(self.section))
        self.assertTrue(self.section.displays_none.isVisibleTo(self.section))
        self.assertEqual(self.section.displays_none.text(), _("gpu.displays.nothing"))

    def test_the_free_outputs_still_follow(self):
        self.assertTrue(self.section.displays_free.isVisibleTo(self.section))


class TestAMonitor(unittest.TestCase):

    def test_the_table_and_no_sentence(self):
        qt.app()
        snapshot = shared_snapshot(EQUIPOS / "i7-6700k")
        index = next(i for i, g in enumerate(snapshot.gpus) if g.vendor == "AMD")
        window, section = _section(snapshot, index)
        self.addCleanup(window.__exit__, None, None, None)
        self.assertTrue(section.displays.isVisibleTo(section))
        self.assertFalse(section.displays_none.isVisibleTo(section))


class TestNoLibrary(unittest.TestCase):

    def test_a_sentence_and_no_table(self):
        qt.app()
        snapshot = shared_snapshot(EQUIPOS / "qemu-kvm")
        index = 0
        self.assertEqual(snapshot.gpus[index].apis, ())
        window, section = _section(snapshot, index)
        self.addCleanup(window.__exit__, None, None, None)
        self.assertFalse(section.apis.isVisibleTo(section))
        self.assertTrue(section.apis_none.isVisibleTo(section))


if __name__ == "__main__":
    unittest.main()
