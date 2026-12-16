"""The DRM requests are the kernel's numbers, from the one `iowr` that
amdgpu, i915 and modesetting now share (each had its own copy)."""

import unittest

from silux import amdgpu, drmmode, i915


class TestDrmRequests(unittest.TestCase):

    def test_modesettings_requests_are_libdrms(self):
        # DRM_IOCTL_MODE_GETRESOURCES, GETCRTC, GETENCODER and GETCONNECTOR,
        # as <drm/drm.h> builds them for these structures' sizes.
        self.assertEqual((drmmode.GETRESOURCES, drmmode.GETCRTC, drmmode.GETENCODER,
                          drmmode.GETCONNECTOR),
                         (0xC04064A0, 0xC06864A1, 0xC01464A6, 0xC05064A7))

    def test_the_drivers_ask_through_the_same_helpers(self):
        self.assertIs(amdgpu.render_node, drmmode.render_node)
        self.assertIs(i915.render_node, drmmode.render_node)
        self.assertEqual(i915._ORDER, drmmode.iowr("d", 0x40 + i915.DRM_I915_GETPARAM,
                                                   i915.ctypes.sizeof(i915._Request)))


if __name__ == "__main__":
    unittest.main()
