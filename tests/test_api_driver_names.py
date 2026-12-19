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


class TestTheStructures(unittest.TestCase):
    """The sizes <vulkan/vulkan_core.h> gives them on x86-64."""

    def test_driver_properties(self):
        self.assertEqual(ctypes.sizeof(gpuapi._VkDriverProps), 536)
        self.assertEqual(gpuapi._VkDriverProps.driverName.offset, 20)

    def test_properties2_puts_the_properties_after_its_head(self):
        self.assertEqual(gpuapi._VkProps2.properties.offset, 16)


if __name__ == "__main__":
    unittest.main()
