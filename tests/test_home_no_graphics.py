"""Home's graphics card says «no graphics card» only when it means none.

It said «Sin gráfica detectada» whatever the reason. A machine with nothing
on its PCI bus has none (a virtual machine with no emulated graphics): the
card goes (docs/convenciones.md), whether drm.ko was loaded or not. With
drm.ko not loaded, a GPU on the bus is named without its driver. Where the
graphics can't be seen at all (neither DRM nor the PCI bus in sysfs), «—»
with why on hover. A machine described by a device tree, whose graphics
may be on the platform bus with its driver not loaded, says so too; no dump
has one yet (docs/pendientes.md).

Each case is qemu-kvm's guest, with its emulated card (bochs-drm) and as it
would be started without one, or without parts of its sysfs.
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
    """Whether Home shows its graphics, the name it gives them in the header
    and why there is none. The header's row and the card come and go
    together, and say the same why."""
    qt.app()
    with pantalla.Ventana(snapshot) as window:
        window.select_section("Inicio")
        qt.app().processEvents()
        home = window.stack.currentWidget()
        card = home.gpu
        name, value = home.facts["home.card.gpu"]
        shown = card.isVisibleTo(card.parentWidget())
        assert name.isVisibleTo(home) == value.isVisibleTo(home) == shown
        assert snapshot.gpus or value.toolTip() == card.nombre.toolTip()
        return shown, value.text(), value.toolTip()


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

    def test_without_drm_loaded_the_bus_names_it(self):
        # drm.ko not loaded (a module, nomodeset): no /sys/class/drm, and the
        # PCI bus still has the guest's card, named without its driver.
        snapshot = _without("/sys/class/drm")
        self.assertEqual(len(snapshot.gpus), 1)
        shown, name, _why = _card(snapshot)
        self.assertTrue(shown)
        self.assertNotEqual(name, render.DASH)

    def test_without_drm_and_no_card_on_the_bus_the_card_goes(self):
        # A guest with no emulated graphics and drm.ko never loaded.
        bus = [g.pci_slot for g in shared_snapshot(DUMP).gpus if g.pci_slot]
        snapshot = _without("/sys/class/drm", *(f"/sys/bus/pci/devices/{slot}" for slot in bus))
        self.assertEqual(snapshot.gpus, ())
        self.assertFalse(_card(snapshot)[0])

    def test_where_it_cant_be_seen_a_dash_with_why(self):
        # Neither DRM nor the PCI bus in sysfs: the graphics may be there,
        # unseen.
        snapshot = _without("/sys/class/drm", "/sys/bus/pci")
        self.assertEqual(snapshot.gpus, ())
        shown, name, why = _card(snapshot)
        self.assertTrue(shown)
        self.assertEqual(name, render.DASH)
        self.assertIn(_("prov.drm.nosysfs"), why)

    def test_an_empty_device_tree_folder_isnt_a_device_tree(self):
        # The kernel makes /sys/firmware/devicetree with CONFIG_OF on any
        # machine (an arm64 server booted by ACPI, x86's empty root): only
        # its root's `compatible` says the machine is described by one.
        bus = [g.pci_slot for g in shared_snapshot(DUMP).gpus if g.pci_slot]
        with volcado.mounted(DUMP) as root:
            (pathlib.Path(root) / "sys" / "firmware" / "devicetree").mkdir(parents=True)
            for folder in ("/sys/class/drm", *(f"/sys/bus/pci/devices/{s}" for s in bus)):
                target = pathlib.Path(root) / folder.lstrip("/")
                if target.is_symlink() or target.is_file():
                    target.unlink()
                elif target.exists():
                    shutil.rmtree(target)
            collector = Collector()
            try:
                snapshot = second_snapshot(collector)
            finally:
                collector.close()
        self.assertEqual(snapshot.gpus, ())
        self.assertFalse(_card(snapshot)[0])


if __name__ == "__main__":
    unittest.main()
