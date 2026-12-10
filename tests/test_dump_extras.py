"""What a dump carries beyond what the Collector reads today: what a fix
for another machine's report will need.

An eMMC and a microSD came out as «SSD» with no model, and their dumps had
only the card's serial: nothing to write the fix from. An idle Ryzen showed
its threads at the policy's floor, and the dump didn't have the floor.
"""

import pathlib
import unittest

from silux import volcado

EQUIPOS = pathlib.Path(__file__).resolve().parent / "fixtures" / "equipos"

# A Braswell Chromebook: an eMMC and a USB stick behind a UAS adapter.
CARD = "/sys/devices/pci0000:00/0000:00:10.0/mmc_host/mmc0/mmc0:0001"
ADAPTER = "/sys/devices/pci0000:00/0000:00:14.0/usb2/2-3"
HUB = "/sys/devices/pci0000:00/0000:00:14.0/usb2"


class TestTheCardAndTheAdapter(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls._mount = volcado.mounted(EQUIPOS / "celeron-n3060")
        root = cls._mount.__enter__()
        # Not in this dump, which predates them: the files the kernel adds
        # to an eMMC card (drivers/mmc/core/mmc.c, its formats) and to a
        # UAS interface (class 08, SCSI 06, protocol 62).
        card = root / CARD.lstrip("/")
        for name, text in (("type", "MMC\n"), ("manfid", "0x000045\n"),
                           ("name", "DF4032\n"), ("life_time", "0x01 0x01\n"),
                           ("pre_eol_info", "0x01\n"), ("cid", "4501004446343033320a\n")):
            (card / name).write_text(text)
        interface = root / f"{ADAPTER}/2-3:1.0".lstrip("/")
        (interface / "bInterfaceSubClass").write_text("06\n")
        (interface / "bInterfaceProtocol").write_text("62\n")
        cls.files, _folders = volcado._block_extras()

    @classmethod
    def tearDownClass(cls):
        cls._mount.__exit__(None, None, None)

    def test_the_emmcs_kind_name_maker_and_wear(self):
        for name in ("type", "name", "manfid", "life_time", "pre_eol_info", "rev"):
            with self.subTest(name=name):
                self.assertIn(f"/sys/class/block/mmcblk0/device/{name}", self.files)

    def test_never_its_serial(self):
        self.assertNotIn("/sys/class/block/mmcblk0/device/serial", self.files)
        # The CID carries the serial too.
        self.assertNotIn("/sys/class/block/mmcblk0/device/cid", self.files)

    def test_the_usb_adapter_and_how_it_talks(self):
        for name in ("idVendor", "idProduct", "manufacturer", "product", "speed", "version"):
            with self.subTest(name=name):
                self.assertIn(f"{ADAPTER}/{name}", self.files)
        for name in ("bInterfaceClass", "bInterfaceSubClass", "bInterfaceProtocol"):
            with self.subTest(name=name):
                self.assertIn(f"{ADAPTER}/2-3:1.0/{name}", self.files)

    def test_not_the_hub_above_it(self):
        self.assertFalse([path for path in self.files
                          if path.startswith(f"{HUB}/") and not path.startswith(f"{ADAPTER}/")])

    def test_nothing_from_a_disk_on_neither(self):
        # The eMMC's boot areas are its own disk's: nothing of a card or an
        # adapter is looked for beyond the card itself.
        self.assertFalse([path for path in self.files
                          if "/mmcblk0boot0/device/" in path])


class TestEveryFrequencyPolicy(unittest.TestCase):

    def test_the_floor_and_the_rest_of_each_policy(self):
        with volcado.mounted(EQUIPOS / "ryzen7-5700x-7900gre") as root:
            # Not in this dump, which predates it: what amd-pstate publishes.
            policy = root / "sys/devices/system/cpu/cpufreq/policy0"
            (policy / "scaling_min_freq").write_text("1742662\n")
            (policy / "amd_pstate_lowest_nonlinear_freq").write_text("1742662\n")
            files = volcado._cpufreq_extras()
        for name in ("scaling_min_freq", "amd_pstate_lowest_nonlinear_freq",
                     "scaling_max_freq", "scaling_driver"):
            with self.subTest(name=name):
                self.assertIn(f"/sys/devices/system/cpu/cpufreq/policy0/{name}", files)
        policies = {path.split("/")[6] for path in files}
        self.assertEqual(len(policies), 16)


class TestEveryUsbRootHub(unittest.TestCase):
    """A USB chip's key carries its root hub's version («usbv2», as udev's
    ID_PATH_WITH_USB_REVISION): a dump without it keys the chip otherwise
    than the machine does."""

    def test_each_root_hubs_version_and_no_other_hubs(self):
        controller = ("/sys/devices/pci0000:00/0000:00:02.1/0000:05:00.0/0000:06:08.0"
                      "/0000:09:00.0/0000:0a:0c.0/0000:0d:00.0")
        with volcado.mounted(EQUIPOS / "ryzen9-7950x") as root:
            # Not in this dump, which predates it.
            for hub, version in (("usb6", " 2.00"), ("usb7", " 3.10"), ("usb6/6-8", " 2.10")):
                (root / controller.lstrip("/") / hub / "version").write_text(version + "\n")
            files = volcado._usb_root_extras()
        self.assertIn(f"{controller}/usb6/version", files)
        self.assertIn(f"{controller}/usb7/version", files)
        self.assertNotIn(f"{controller}/usb6/6-8/version", files)


if __name__ == "__main__":
    unittest.main()
