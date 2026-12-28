"""The device tree, where there is no DMI.

The machines are MADE UP (`tests/made_up_arm.py`), for what the one dump with
a device tree, a Raspberry Pi 3 B+'s, can't show.
"""

import pathlib
import unittest

from silux import volcado
from silux.providers import devicetree
from tests import made_up_arm
from tests.architecture import is_x86
from tests.test_equipos import EQUIPOS, shared_snapshot, volcados


class TestReading(unittest.TestCase):

    def test_the_model_and_the_list_without_their_nuls(self):
        with made_up_arm.mounted(made_up_arm.device_tree()):
            self.assertTrue(devicetree.is_described())
            self.assertEqual(devicetree.model(), made_up_arm.PI_MODEL)
            self.assertEqual(devicetree.compatible(),
                             ("raspberrypi,3-model-b-plus", "brcm,bcm2837"))

    def test_by_the_link_the_kernel_keeps(self):
        """`/proc/device-tree` is the ABI; where it leads may change."""
        with made_up_arm.mounted({}) as root:
            elsewhere = root / "sys/firmware/devicetree/another"
            elsewhere.mkdir(parents=True)
            (elsewhere / "model").write_bytes(b"A board\0")
            (root / "proc").mkdir(exist_ok=True)
            (root / "proc/device-tree").symlink_to("../sys/firmware/devicetree/another")
            self.assertEqual(devicetree.model(), "A board")

    def test_an_empty_root_describes_nothing(self):
        # What the kernel makes with CONFIG_OF on a machine started with ACPI.
        with made_up_arm.mounted(made_up_arm.device_tree(None, None, None)):
            self.assertFalse(devicetree.is_described())
            self.assertIsNone(devicetree.model())
            self.assertEqual(devicetree.compatible(), ())

    def test_no_x86_dump_has_one(self):
        for folder in volcados():
            with self.subTest(folder.name):
                self.assertEqual((folder / "proc/device-tree").exists(),
                                 not is_x86(shared_snapshot(folder)))

    def test_an_x86_reads_none(self):
        with volcado.mounted(EQUIPOS / "i5-10400") as root:
            self.assertFalse(devicetree.is_described())
            self.assertFalse((pathlib.Path(root) / "proc/device-tree").exists())


if __name__ == "__main__":
    unittest.main()
