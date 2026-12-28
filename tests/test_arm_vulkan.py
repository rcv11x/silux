"""Which Vulkan device is a SoC's own graphics, that has no PCI id to look for.

The Adreno's is REAL, a Snapdragon X Plus's
(`tests/fixtures/equipos/snapdragon-x1p-64-100`). The others are MADE UP from
what each Mesa driver answers (`vendorID`, `deviceID` and `deviceType` in
src/broadcom/vulkan/v3dv_device.c, src/panfrost/vulkan/
panvk_vX_physical_device.c and src/asahi/vulkan/hk_physical_device.c, Mesa
26.3): none has been seen on its board.
"""

import unittest
from unittest import mock

from silux.model import GpuMemory
from silux.providers import gpu_apis

ADRENO = {"name": "Adreno X1-85", "kind": "integrada", "vendor_id": 0x5143, "device_id": 0x43050C01,
          "device_memory_bytes": 12129927168}
V3D = {"name": "V3D 7.1.7.0", "kind": "integrada", "vendor_id": 0x14E4, "device_id": 0x55701C33}
MALI = {"name": "Mali-G610", "kind": "integrada", "vendor_id": 0x13B5, "device_id": 0xA8670000}
APPLE = {"name": "Apple M1 (G13G B1)", "kind": "integrada", "vendor_id": 0x10005, "device_id": 0}
LLVMPIPE = {"name": "llvmpipe (LLVM 21.1.0, 128 bits)", "kind": "CPU", "vendor_id": 0x10005,
            "device_id": 0}
RADEON = {"name": "AMD Radeon RX 6600", "kind": "dedicada", "vendor_id": 0x1002, "device_id": 0x73FF}

SOC = {"on_soc": True}
ONLY_THE_PICTURE = {"on_soc": True, "display_only": True}
CARD = {"vendor_id": 0x1002, "device_id": 0x73FF}


class TestWhoseItIs(unittest.TestCase):

    def found(self, gpu: dict, devices: list, gpus: list):
        with mock.patch.object(gpu_apis, "_renders", lambda one: not one.get("display_only")):
            return gpu_apis._vulkan_of(gpu, devices) or gpu_apis._vulkan_on_soc(gpu, devices, gpus)

    def test_the_only_one_there_is(self):
        for device in (ADRENO, V3D, MALI, APPLE):
            # The processor drawing is offered beside it wherever Mesa's is installed.
            for devices in ([device], [LLVMPIPE, device], [device, LLVMPIPE]):
                with self.subTest(device["name"], devices=len(devices)):
                    self.assertIs(self.found(SOC, devices, [SOC]), device)

    def test_not_the_part_that_only_puts_the_picture_out(self):
        """A Raspberry Pi 4 and 5's vc4, beside its V3D."""
        gpus = [ONLY_THE_PICTURE, SOC]
        self.assertIsNone(self.found(ONLY_THE_PICTURE, [V3D], gpus))
        self.assertIs(self.found(SOC, [V3D], gpus), V3D)

    def test_each_its_own_beside_a_card(self):
        """An RK3588 or an Ampere with a Radeon in its slot."""
        devices, gpus = [RADEON, MALI, LLVMPIPE], [SOC, CARD]
        self.assertIs(self.found(SOC, devices, gpus), MALI)
        self.assertIs(self.found(CARD, devices, gpus), RADEON)

    def test_two_drivers_for_one(self):
        other = {**MALI, "name": "Mali-G610 by another driver"}
        self.assertIs(self.found(SOC, [MALI, other], [SOC]), MALI)

    def test_nothing_where_nothing_says_it(self):
        self.assertIsNone(self.found(SOC, [], [SOC]))
        self.assertIsNone(self.found(SOC, [LLVMPIPE], [SOC]))
        self.assertIsNone(self.found(SOC, [MALI, V3D], [SOC]))
        self.assertIsNone(self.found(SOC, [MALI], [SOC, dict(SOC)]))
        # And a card of the bus is still told by its ids alone.
        self.assertIsNone(self.found({"vendor_id": 0x10DE, "device_id": 0x2484}, [MALI], []))


class TestItsMemory(unittest.TestCase):

    def test_the_systems_and_none_of_its_own(self):
        gpu = dict(SOC)
        gpu_apis._vulkan_memory(gpu, ADRENO)
        self.assertEqual(gpu["memory"], GpuMemory(gtt_total_bytes=ADRENO["device_memory_bytes"]))
        # A card's stays its own.
        card = {**CARD, "integrated": False}
        gpu_apis._vulkan_memory(card, {**RADEON, "device_memory_bytes": 8 << 30})
        self.assertEqual(card["memory"], GpuMemory(total_bytes=8 << 30))


if __name__ == "__main__":
    unittest.main()
