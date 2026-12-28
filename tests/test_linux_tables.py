"""What Silux takes from the kernel's source for machines without CPUID or DMI
(`tools/gen_linux_tables.py`): the ARM cores libcpuid lacks, a device tree's
makers and which of its entries are a SoC."""

import json
import pathlib
import unittest

from silux import db
from tools import gen_linux_tables as generator


class TestTheTables(unittest.TestCase):

    def test_a_core_libcpuid_lacks_goes_by_the_kernels_name_alone(self):
        core = db.identify_arm(0x41, 0xD8C)
        self.assertEqual((core.get("vendor"), core.get("part_name")), ("ARM", "C1-Ultra"))
        self.assertIsNone(core.codename)
        self.assertIsNone(core.technology)

    def test_libcpuids_come_first(self):
        self.assertEqual(db.identify_arm(0x41, 0xD03).codename, "Apollo")

    def test_a_soc_is_one_the_kernel_lists(self):
        for compatible, soc in (
                (("raspberrypi,3-model-b-plus", "brcm,bcm2837"), "brcm,bcm2837"),
                (("radxa,rock-5b", "rockchip,rk3588"), "rockchip,rk3588"),
                (("starfive,visionfive-2-v1.3b", "starfive,jh7110"), "starfive,jh7110"),
                (("apple,j274", "apple,t8103", "apple,arm-platform"), "apple,t8103"),
                # The chip before its family, which the last entry is.
                (("libretech,aml-s905x-cc", "amlogic,s905x", "amlogic,meson-gxl"),
                 "amlogic,s905x"),
                (("microsoft,denali-lcd", "microsoft,denali", "qcom,x1p64100", "qcom,x1e80100"),
                 "qcom,x1p64100"),
                (("lenovo,thinkpad-t14s", "qcom,x1e78100", "qcom,x1e80100"), "qcom,x1e78100"),
                # But no module or board of the chip's own maker.
                (("nvidia,p3737-0000+p3701-0000", "nvidia,p3701-0000", "nvidia,tegra234"),
                 "nvidia,tegra234"),
                (("marvell,cn9131-db", "marvell,cn9130", "marvell,armada-ap807-quad",
                  "marvell,armada-ap807"), "marvell,cn9130"),
                (("arm,juno-r2", "arm,juno", "arm,vexpress"), None),
                (("linux,dummy-virt",), None), ((), None)):
            with self.subTest(compatible):
                self.assertEqual(db.device_tree_soc(compatible), soc)

    def test_linuxs_own_prefix_is_nobodys_brand(self):
        self.assertIsNone(db.device_tree_vendor("linux,dummy-virt"))
        self.assertEqual(db.device_tree_vendor("brcm,bcm2837"), "Broadcom Corporation")

    def test_both_say_which_linux_they_are_from(self):
        folder = pathlib.Path(db.__file__).parent
        for name in ("arm_cores.json", "device_tree.json", "network_cards.json"):
            with self.subTest(name):
                self.assertRegex(json.loads((folder / name).read_text())["linux"], r"^v\d+\.\d+$")


class TestTheGenerator(unittest.TestCase):

    def test_a_chip_and_its_family(self):
        try:
            import yaml  # noqa: F401
        except ImportError:
            self.skipTest("without PyYAML, which only the generator uses")
        schema = """
properties:
  $nodename: {const: '/'}
  compatible:
    oneOf:
      - items: [{enum: [libretech,aml-s905x-cc]}, {const: 'amlogic,s905x'},
                {const: 'amlogic,meson-gxl'}]
      - items: [{const: 'x,board'}, {const: 'qcom,x1p64100'}, {const: 'qcom,x1e80100'}]
      - items: [{const: 'x,board'}, {const: 'nvidia,p3701-0000'}, {const: 'nvidia,tegra234'}]
      - items: [{const: 'x,board'}, {const: 'module,m1234'}, {const: 'fsl,imx8mm'}]
"""
        self.assertEqual(generator.socs([schema]), [
            "amlogic,meson-gxl", "amlogic,s905x", "fsl,imx8mm", "nvidia,tegra234",
            "qcom,x1e80100", "qcom,x1p64100"])

    def test_only_what_libcpuid_lacks_with_a_name_to_read(self):
        source = ("#define ARM_CPU_IMP_ARM\t0x41\n#define ARM_CPU_IMP_APPLE\t0x61\n"
                  "#define ARM_CPU_PART_FOUNDATION\t0xD00\n#define ARM_CPU_PART_CORTEX_A53\t0xD03\n"
                  "#define ARM_CPU_PART_C1_ULTRA\t0xD8C\n"
                  "#define APPLE_CPU_PART_M4_DONAN_PCORE\t0x053\n")
        self.assertEqual(generator.cores(source),
                         {"65": {"3468": "C1-Ultra"}, "97": {"83": "M4 Donan P-core"}})


if __name__ == "__main__":
    unittest.main()
