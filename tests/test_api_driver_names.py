"""The driver's name in Vulkan and OpenGL, as the driver gives it.

An Arc A770 (December 2026) showed its Vulkan row with no driver, and its
OpenGL one with «tm»: Intel's drivers don't name themselves in the card's
name, as RADV («(RADV GFX1201)») and radeonsi do. Vulkan 1.2's
`VkPhysicalDeviceDriverProperties` gives the driver's own name, and Mesa's
EGL_MESA_query_driver the display's driver («iris»).
"""

import ctypes
import json
import unittest

from silux import gpuapi
from tests.test_equipos import EQUIPOS
from tests.test_volcar_equipo import _herramienta

ARC = "ryzen7-5800x-arc-a770"
ANV = "Intel open-source Mesa driver"


def _arc_apis(vulkan_name=None, egl_driver=None):
    """The Arc's APIs, with its recorded answer given the new fields."""
    from silux.collector import Collector

    with _herramienta().mounted(EQUIPOS / ARC) as root:
        recorded = root / "grabado.json"
        data = json.loads(recorded.read_text())
        answer = data["gpuapi"]["consultar"]
        if vulkan_name is not None:
            answer["vulkan"][0]["driver_name"] = vulkan_name
        if egl_driver is not None:
            answer["opengl"]["egl_driver"] = egl_driver
        recorded.write_text(json.dumps(data))
        collector = Collector()
        try:
            snapshot = collector.snapshot()
        finally:
            collector.close()
    gpu = next(g for g in snapshot.gpus if g.driver == "i915")
    return {api.name: api for api in gpu.apis}


class TestOnTheArc(unittest.TestCase):

    def test_vulkan_says_its_driver(self):
        self.assertEqual(_arc_apis(vulkan_name=ANV)["Vulkan"].extra, ANV)

    def test_opengl_says_iris(self):
        self.assertEqual(_arc_apis(egl_driver="iris")["OpenGL"].implementation, "iris")

    def test_a_dump_from_before_as_before(self):
        apis = _arc_apis()
        self.assertIsNone(apis["Vulkan"].extra)
        self.assertIsNone(apis["OpenGL"].implementation)


class TestEglNamesOnlyIntelsDriver(unittest.TestCase):
    """EGL's display driver is the card's only where the card's OpenGL driver
    doesn't name itself (i915, xe). Elsewhere it names what drew the
    display: «virtio_gpu» under virgl, «swrast» under llvmpipe."""

    def test_virgl_says_no_driver_as_before(self):
        from silux.collector import Collector

        with _herramienta().mounted(EQUIPOS / "qemu-kvm-virtio") as root:
            recorded = root / "grabado.json"
            data = json.loads(recorded.read_text())
            data["gpuapi"]["consultar"]["opengl"]["egl_driver"] = "virtio_gpu"
            recorded.write_text(json.dumps(data))
            collector = Collector()
            try:
                snapshot = collector.snapshot()
            finally:
                collector.close()
        opengl = [api for gpu in snapshot.gpus for api in gpu.apis if api.name == "OpenGL"]
        self.assertTrue(opengl)
        self.assertEqual([api.implementation for api in opengl], [None])


class TestVulkansInstance(unittest.TestCase):
    """The instance asks for the loader's own version, to ask a 1.2 card its
    driver's name; refused (an implicit layer, an odd driver), it asks 1.0
    again, as before, and still lists the cards."""

    def test_refused_it_asks_1_0(self):
        from unittest import mock

        asked = []

        class Loader:
            def vkEnumerateInstanceVersion(self, version):
                version._obj.value = gpuapi.VK_API_1_2 | (1 << 12)
                return 0

            def vkCreateInstance(self, info, _allocator, _instance):
                api = info._obj.pApplicationInfo.contents.apiVersion
                asked.append(api)
                return 0 if api == gpuapi.VK_API_1_0 else -9

            def vkEnumeratePhysicalDevices(self, _instance, count, _devices):
                count._obj.value = 0
                return 0

            def vkDestroyInstance(self, _instance, _allocator):
                pass

        with mock.patch.object(gpuapi, "_load", return_value=Loader()):
            self.assertEqual(gpuapi.vulkan(), [])
        self.assertEqual(asked, [gpuapi.VK_API_1_2 | (1 << 12), gpuapi.VK_API_1_0])


class TestTheStructures(unittest.TestCase):
    """The sizes <vulkan/vulkan_core.h> gives them on x86-64."""

    def test_driver_properties(self):
        self.assertEqual(ctypes.sizeof(gpuapi._VkDriverProps), 536)
        self.assertEqual(gpuapi._VkDriverProps.driverName.offset, 20)

    def test_properties2_puts_the_properties_after_its_head(self):
        self.assertEqual(gpuapi._VkProps2.properties.offset, 16)


if __name__ == "__main__":
    unittest.main()
