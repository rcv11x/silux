"""A camera's name isn't cut at its first colon.

A Logitech C310 writes no product of its own, so the UVC driver names it
«UVC Camera (046d:081b)», and Devices cut it at the first «:», «UVC Camera
(046d» (December 2026, `ryzen9-9950x3d`). V4L2 separates with «: », and that
filler gives way to the name usb.ids has, as the USB list shows it.
"""

import unittest

from tests.test_equipos import EQUIPOS, shared_snapshot


class TestCameraName(unittest.TestCase):

    def test_the_c310_by_its_usb_name(self):
        names = {c.name for c in shared_snapshot(EQUIPOS / "ryzen9-9950x3d").cameras}
        self.assertIn("Webcam C310", names)
        # A camera with its own name keeps it, without what V4L2 adds.
        self.assertIn("UGREEN Camera 4K", names)
        self.assertFalse(any(n and n.startswith("UVC Camera") for n in names))


if __name__ == "__main__":
    unittest.main()
