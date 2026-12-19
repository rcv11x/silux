"""The Mesa driver OpenGL names in its card's name, and nothing else.

An Arc A770 (December 2026) showed «tm (Mesa 26.3.2)» as its OpenGL driver:
the name was the first lowercase word opening a parenthesis, and its card is
«Mesa Intel(R) Arc(tm) A770 Graphics (DG2)». Intel's integrated GPUs never
showed it: they write «(R)», in capitals. A legal mark is never a driver,
and without a driver in the name none is shown.
"""

import unittest

from silux.providers.gpu_apis import _gl_implementation
from tests.screens import section

ARC = "ryzen7-5800x-arc-a770"


class TestTheDriverInTheName(unittest.TestCase):

    def test_what_each_renderer_says(self):
        cases = {
            "Mesa Intel(R) Arc(tm) A770 Graphics (DG2)": None,
            "Mesa Intel(R) UHD Graphics 630 (CML GT2)": None,
            "AMD Radeon RX 570 Series (radeonsi, polaris10, ACO, DRM 3.64, 7.3.8-1-cachyos)":
                "radeonsi",
            "llvmpipe (LLVM 22.1.8, 256 bits)": None,
            "Some GPU(tm) (r) (c) (zink, Vulkan)": "zink",
        }
        for renderer, driver in cases.items():
            with self.subTest(renderer=renderer):
                self.assertEqual(_gl_implementation(renderer), driver)

    def test_the_arc_s_page_says_no_tm(self):
        page = section(ARC, "Gráficos")
        opengl = next(line for line in page.splitlines() if line.startswith("| OpenGL |"))
        self.assertNotIn("tm", opengl)
        self.assertIn("26.3.2", opengl)


if __name__ == "__main__":
    unittest.main()
