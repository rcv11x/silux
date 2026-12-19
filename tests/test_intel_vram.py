"""A dedicated Intel card's memory, as its driver probed it.

An Arc A770 (December 2026) showed «15.9 GiB» of its 16: that was Vulkan's
heap, what the driver can share out, given as the card's total. i915 and xe
publish no VRAM in sysfs, but their memory-region queries on the render
node do: the device-local regions' size. The driver's, when it answers,
and Vulkan's otherwise, as before.
"""

import ctypes
import json
import unittest

from silux import i915, xe
from tests.test_equipos import EQUIPOS
from tests.test_volcar_equipo import _herramienta

GiB = 1024 ** 3
ARC = "ryzen7-5800x-arc-a770"


def _i915_answer(regions) -> bytes:
    """A `drm_i915_query_memory_regions` with `regions`: (class, bytes)."""
    head = len(regions).to_bytes(4, "little") + bytes(12)
    return head + b"".join(bytes(i915._RegionInfo(memory_class=c, probed_size=size))
                           for c, size in regions)


def _xe_answer(regions) -> bytes:
    head = len(regions).to_bytes(4, "little") + bytes(4)
    return head + b"".join(bytes(xe._Region(mem_class=c, total_size=size))
                           for c, size in regions)


class TestTheAnswers(unittest.TestCase):

    def test_the_structures_are_the_kernel_s_size(self):
        self.assertEqual(ctypes.sizeof(i915._RegionInfo), 88)
        self.assertEqual(ctypes.sizeof(xe._Region), 88)
        self.assertEqual(ctypes.sizeof(i915._Query), 16)
        self.assertEqual(ctypes.sizeof(i915._QueryItem), 24)
        self.assertEqual(ctypes.sizeof(xe._Query), 40)

    def test_i915_counts_the_device_s_regions_only(self):
        answer = _i915_answer([(0, 32 * GiB), (1, 16 * GiB)])
        self.assertEqual(i915.local_memory_of(answer), 16 * GiB)

    def test_i915_integrated_has_none(self):
        self.assertIsNone(i915.local_memory_of(_i915_answer([(0, 32 * GiB)])))

    def test_xe_counts_its_vram(self):
        answer = _xe_answer([(0, 32 * GiB), (1, 12 * GiB)])
        self.assertEqual(xe.vram_of(answer), 12 * GiB)

    def test_xe_integrated_has_none(self):
        self.assertIsNone(xe.vram_of(_xe_answer([(0, 32 * GiB)])))

    def test_a_short_answer_is_none(self):
        self.assertIsNone(i915.local_memory_of(b"\x01\x00"))
        self.assertIsNone(xe.vram_of(_xe_answer([(1, 8 * GiB)])[:20]))


def _arc_memory(local_memory_bytes=None):
    """The Arc's dump's video memory total, with the i915 answer it recorded
    and, if given, the memory query's answer added to it."""
    from silux.collector import Collector

    with _herramienta().mounted(EQUIPOS / ARC) as root:
        recorded = root / "grabado.json"
        data = json.loads(recorded.read_text())
        if local_memory_bytes is not None:
            for answer in data["i915"].values():
                answer["local_memory_bytes"] = local_memory_bytes
        recorded.write_text(json.dumps(data))
        collector = Collector()
        try:
            snapshot = collector.snapshot()
        finally:
            collector.close()
    return next(g for g in snapshot.gpus if g.driver == "i915").memory.total_bytes


class TestOnTheArc(unittest.TestCase):

    def test_the_driver_s_memory_wins(self):
        self.assertEqual(_arc_memory(16 * GiB), 16 * GiB)

    def test_without_it_vulkan_s_as_before(self):
        # A dump from before the query was asked: Vulkan's heap.
        self.assertEqual(_arc_memory(), 17_079_205_888)


if __name__ == "__main__":
    unittest.main()
