"""virtio-gpu, GNOME Boxes' and virt-manager's default, is an emulated GPU.

The kernel hangs its DRM device from the transport's (`drm_dev_alloc(&driver,
vdev->dev.parent)` in virtgpu_drv.c), whose driver is `virtio-pci`: not in
the list of virtual drivers, so the page read «Driver: virtio-pci» with a
real card's gaps. The GPU's driver is the virtio child's.

The dump is the QEMU machine's, with its standard VGA turned into a
virtio-vga as the kernel lays it out: the PCI device with `virtio-pci`, and
`virtio0` below with `virtio_gpu`.
"""

import os
import pathlib
import shutil
import tempfile
import unittest

from silux import volcado
from silux.collector import Collector
from tests.test_equipos import EQUIPOS


def _as_virtio(root: pathlib.Path) -> None:
    pci = root / "sys" / "devices" / "pci0000:00" / "0000:00:02.0"
    drivers = root / "sys" / "bus"
    for kind, name in (("pci", "virtio-pci"), ("virtio", "virtio_gpu")):
        (drivers / kind / "drivers" / name).mkdir(parents=True, exist_ok=True)
    (pci / "driver").unlink()
    os.symlink("../../../bus/pci/drivers/virtio-pci", pci / "driver")
    (pci / "vendor").write_text("0x1af4\n")
    (pci / "device").write_text("0x1050\n")
    child = pci / "virtio0"
    child.mkdir()
    os.symlink("../../../../bus/virtio/drivers/virtio_gpu", child / "driver")


class TestVirtioGpu(unittest.TestCase):

    def test_it_is_virtual(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = pathlib.Path(tmp) / "qemu-virtio"
            shutil.copytree(EQUIPOS / "qemu-kvm", folder, symlinks=True)
            _as_virtio(folder)
            with volcado.mounted(folder):
                collector = Collector()
                try:
                    snapshot = collector.snapshot()
                finally:
                    collector.close()
        gpu = snapshot.gpus[0]
        self.assertEqual(gpu.driver, "virtio_gpu")
        self.assertTrue(gpu.virtual)

        # On the page, as bochs: what an emulated GPU lacks is said, not dashed.
        from silux.i18n import _
        from silux.ui import full_report
        from tests import qt

        qt.app()
        page = full_report.build(snapshot, sections=["graficos"])
        self.assertIn(_("gpu.na.virtual.card"), page)
        self.assertNotIn("virtio-pci", page)


if __name__ == "__main__":
    unittest.main()
