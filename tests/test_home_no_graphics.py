"""Home's graphics card says «no graphics card» only when it means none.

It said «Sin gráfica detectada» whatever the reason. A server or a virtual
machine with no emulated graphics has none: the card goes
(docs/convenciones.md). Where the graphics can't be seen (no DRM in sysfs),
«—» with why on hover. A machine described by a device tree, whose graphics
is on the platform bus and may have its driver not loaded, says so too; no
dump has one yet (docs/pendientes.md).

Each case is qemu-kvm's guest, with its emulated card (bochs-drm) and as it
would be started without one, or without DRM in its sysfs.
"""

import pathlib
import shutil
import unittest

from silux import render, volcado
from silux.collector import Collector
from silux.i18n import _
from tests import pantalla, qt
from tests.interval import second_snapshot
from tests.test_equipos import EQUIPOS, shared_snapshot

DUMP = EQUIPOS / "qemu-kvm"


def _without(*folders: str):
    """The guest's snapshot with these folders taken out of its dump."""
    with volcado.mounted(DUMP) as root:
        for folder in folders:
            target = pathlib.Path(root) / folder.lstrip("/")
            if target.is_symlink() or target.is_file():
                target.unlink()
            elif target.exists():
                shutil.rmtree(target)
        collector = Collector()
        try:
            return second_snapshot(collector)
        finally:
            collector.close()


def _card(snapshot):
    qt.app()
    with pantalla.Ventana(snapshot) as window:
        window.select_section("Inicio")
        qt.app().processEvents()
        card = window.stack.currentWidget().gpu
        return card.isVisibleTo(card.parentWidget()), card.nombre.text(), card.nombre.toolTip()


class TestHomesGraphicsCard(unittest.TestCase):

    def test_a_card_shows_its_name(self):
        shown, name, _why = _card(shared_snapshot(DUMP))
        self.assertTrue(shown)
        self.assertNotEqual(name, render.DASH)

    def test_without_one_the_card_goes(self):
        # Started with no emulated graphics: no DRM card, nothing of display
        # class on its PCI bus.
        bus = [g.pci_slot for g in shared_snapshot(DUMP).gpus if g.pci_slot]
        snapshot = _without(*(f"/sys/class/drm/{c}" for c in ("card0", "card0-Virtual-1")),
                            *(f"/sys/bus/pci/devices/{slot}" for slot in bus))
        self.assertEqual(snapshot.gpus, ())
        self.assertFalse(_card(snapshot)[0])

    def test_where_it_cant_be_seen_a_dash_with_why(self):
        # No DRM in sysfs at all: the graphics may be there, unseen.
        snapshot = _without("/sys/class/drm")
        self.assertEqual(snapshot.gpus, ())
        shown, name, why = _card(snapshot)
        self.assertTrue(shown)
        self.assertEqual(name, render.DASH)
        self.assertIn(_("prov.drm.nosysfs"), why)


if __name__ == "__main__":
    unittest.main()
