"""What a board is called when its SMBIOS table is U-Boot's, made from the
device tree: the maker is the prefix of `compatible` and the product, `model`
(`sysinfo_to_dt`, lib/smbios.c, U-Boot 2026.07).

MADE UP, all of them: each `model` and `compatible` is its board's in Linux 7.4
(arch/arm64/boot/dts), or the firmware's for a Raspberry Pi. None has been seen
starting by UEFI.
"""

import unittest

from silux import render
from tests import made_up_arm as made_up

BOARDS = (
    # model, compatible, and how it is called with that table or without.
    ("Raspberry Pi 4 Model B Rev 1.4", ("raspberrypi,4-model-b", "brcm,bcm2711"),
     "Raspberry Pi 4 Model B Rev 1.4", "Broadcom BCM2711"),
    ("Raspberry Pi 5 Model B Rev 1.0", ("raspberrypi,5-model-b", "brcm,bcm2712"),
     "Raspberry Pi 5 Model B Rev 1.0", "Broadcom BCM2712"),
    ("Radxa ROCK 5B", ("radxa,rock-5b", "rockchip,rk3588"), "Radxa ROCK 5B", "Rockchip RK3588"),
    ("ArmSoM Sige5", ("armsom,sige5", "rockchip,rk3576"), "ArmSoM Sige5", "Rockchip RK3576"),
    ("Hardkernel ODROID-N2", ("hardkernel,odroid-n2", "amlogic,s922x", "amlogic,g12b"),
     "Hardkernel ODROID-N2", "Amlogic S922X"),
    # Whose company has another name than the brand.
    ("Xunlong Orange Pi 5", ("xunlong,orangepi-5", "rockchip,rk3588s"),
     "Xunlong Orange Pi 5", "Rockchip RK3588S"),
    ("FriendlyElec NanoPi M4", ("friendlyarm,nanopi-m4", "rockchip,rk3399"),
     "FriendlyElec NanoPi M4", "Rockchip RK3399"),
    ("Libre Computer AML-S905X-CC", ("libretech,aml-s905x-cc", "amlogic,s905x", "amlogic,meson-gxl"),
     "Libre Computer AML-S905X-CC", "Amlogic S905X"),
    ("Apple MacBook Air (M1, 2020)", ("apple,j313", "apple,t8103", "apple,arm-platform"),
     "Apple MacBook Air (M1, 2020)", "Apple t8103"),
)


def board(model: str, compatible: tuple[str, ...], dmi: dict | None):
    files = made_up.raspberry_pi() | made_up.device_tree(model, compatible)
    for name, value in (dmi or {}).items():
        files[f"sys/class/dmi/id/{name}"] = value + "\n"
    return made_up.snapshot(files).board


def u_boots(model: str, compatible: tuple[str, ...]) -> dict:
    prefix = compatible[0].partition(",")[0]
    return {"sys_vendor": prefix, "product_name": model, "board_vendor": prefix, "board_name": model}


class TestWhatItIsCalled(unittest.TestCase):

    def test_the_same_with_u_boots_table_and_without_any(self):
        """«raspberrypi Raspberry Pi 4 Model B» with it."""
        for model, compatible, called, soc in BOARDS:
            for dmi in (None, u_boots(model, compatible),
                        dict.fromkeys(("sys_vendor", "product_name", "board_name"), "Unknown")):
                with self.subTest(model, dmi=dmi and dmi["sys_vendor"]):
                    found = board(model, compatible, dmi)
                    self.assertEqual((render.board_name(found), render.soc(found)), (called, soc))
                    # A table there is, and nobody says there isn't.
                    self.assertEqual(found.named_by_device_tree, dmi is None)

    def test_a_tree_without_its_model_names_nothing(self):
        found = board(None, ("radxa,rock-5b", "rockchip,rk3588"),
                      {"board_vendor": "radxa", "board_name": "ROCK 5B"})
        self.assertEqual((found.vendor, found.name), ("radxa", "ROCK 5B"))

    def test_a_makers_own_table_stays(self):
        """A laptop's says more than the tree: which one exactly."""
        found = board("Lenovo ThinkPad T14s Gen 6", ("lenovo,thinkpad-t14s", "qcom,x1e80100"),
                      {"sys_vendor": "LENOVO", "product_name": "21N1", "board_name": "21N1CTO1WW",
                       "product_version": "ThinkPad T14s Gen 6", "board_vendor": "LENOVO"})
        self.assertEqual((found.system_vendor, found.system_name, found.name),
                         ("LENOVO", "21N1", "21N1CTO1WW"))
        self.assertEqual(render.board_name(found), "Lenovo ThinkPad T14s Gen 6")


if __name__ == "__main__":
    unittest.main()
