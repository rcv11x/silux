"""A dump keeps the driver of a keyboard, a mouse or their receiver, and not
what else that driver has.

`driver` is a link to the driver's folder, and there the kernel lists every
device bound to it. Copied whole, the folder of `hid-generic` brought a
paired Bluetooth keyboard's maker and model, which Silux says it leaves out.
"""

import os
import pathlib
import tempfile
import unittest

from silux import sysroot, volcado
from tests.test_equipos import EQUIPOS

DRIVER = "sys/bus/hid/drivers/hid-generic"
WIRED = "0003:8968:4E4B.0005"
# As the kernel names one paired over Bluetooth: bus 5, maker and model.
PAIRED = "0005:05AC:0255.0010"


class TestADriversFolder(unittest.TestCase):
    def test_it_keeps_the_link_and_not_the_paired_devices(self):
        with volcado.mounted(EQUIPOS / "5800x3d"), tempfile.TemporaryDirectory() as out:
            root = pathlib.Path(os.environ[sysroot.VARIABLE])
            driver = root / DRIVER
            driver.mkdir(parents=True, exist_ok=True)
            for folder in (f"sys/devices/pci0000:00/{WIRED}",
                           f"sys/devices/virtual/misc/uhid/{PAIRED}"):
                device = root / folder
                device.mkdir(parents=True)
                (device / "driver").symlink_to(os.path.relpath(driver, device))
                (driver / device.name).symlink_to(os.path.relpath(device, driver))

            wired = f"/sys/devices/pci0000:00/{WIRED}"
            copy = volcado._Copy(pathlib.Path(out))
            copy.directory(wired)
            copy.directory(f"{wired}/driver")

            link = pathlib.Path(out) / wired.lstrip("/") / "driver"
            self.assertEqual(pathlib.Path(os.readlink(link)).name, "hid-generic")
            self.assertTrue((pathlib.Path(out) / DRIVER).is_dir())
            self.assertEqual([p.name for p in pathlib.Path(out).rglob("*")
                              if PAIRED in p.name], [])


if __name__ == "__main__":
    unittest.main()
