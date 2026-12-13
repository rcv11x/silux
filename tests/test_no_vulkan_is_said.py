"""Without Vulkan for any graphics card, Graphics says so, as for OpenCL.

Two Intel desktops on a live system (December 2026) had Vulkan's loader
with NVIDIA's and virtio's drivers and none for their own graphics: no
Vulkan row and no word of why, while OpenCL's absence was said. Vulkan's
query answered, with no device.
"""

import unittest

from silux.i18n import _
from tests.screens import section

NO_VULKAN = ("i5-10400-b560m", "i5-4570")


class TestNoVulkanIsSaid(unittest.TestCase):

    def test_it_is_said(self):
        for dump in NO_VULKAN:
            with self.subTest(dump=dump):
                self.assertIn(_("prov.apis.novulkan"), section(dump, "Gráficos"))

    def test_not_where_there_is_vulkan(self):
        for dump in ("5800x3d", "ryzen5-4600h"):
            with self.subTest(dump=dump):
                self.assertNotIn(_("prov.apis.novulkan"), section(dump, "Gráficos"))


if __name__ == "__main__":
    unittest.main()
