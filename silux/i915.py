"""How many execution units an Intel GPU has, and a dedicated one's memory.

sysfs doesn't say. OpenCL does answer, but its «compute units» are
subslices (sixteen EUs each on Xe-LP), so an 80 EU Iris Xe would show 5.

The driver knows: `DRM_IOCTL_I915_GETPARAM` with `I915_PARAM_EU_TOTAL`, the
same query Mesa and `intel_gpu_top` use, on the render node (readable by
everyone, as in `amdgpu.py`). The chip id is checked against sysfs so the
answer can't be credited to another card.

Only for `i915`: the newer `xe` driver has a different interface.
"""

from __future__ import annotations

import ctypes
import fcntl
import os
from dataclasses import dataclass
from typing import Optional

from .drmmode import iowr, render_node  # noqa: F401  render_node: drm asks it here

# DRM_IOCTL_I915_GETPARAM = DRM_IOWR(DRM_COMMAND_BASE + DRM_I915_GETPARAM, …)
DRM_COMMAND_BASE = 0x40
DRM_I915_GETPARAM = 0x06

# From <drm/i915_drm.h>. ABI: numbers are never reused.
I915_PARAM_CHIPSET_ID = 4
I915_PARAM_SUBSLICE_TOTAL = 33
I915_PARAM_EU_TOTAL = 34


@dataclass(frozen=True)
class DeviceInfo:
    """Each field is None where the driver didn't answer."""

    chipset_id: Optional[int] = None
    eu_total: Optional[int] = None
    subslices: Optional[int] = None
    # A dedicated card's own memory, as the driver probed it (all its
    # device-local regions); None on an integrated GPU, which has none.
    local_memory_bytes: Optional[int] = None


class _Request(ctypes.Structure):
    """`struct drm_i915_getparam`: the parameter and where to write it.

    The pointer is 8-byte aligned, so ctypes pads 4 bytes after the first
    field. The size must be 16 or the kernel won't recognise the ioctl.
    """

    _fields_ = [("param", ctypes.c_int32),
                ("value", ctypes.POINTER(ctypes.c_int32))]


def query(node: str, expected_device_id: Optional[int] = None) -> Optional[DeviceInfo]:
    """Ask the driver. None on any doubt, without complaining."""
    try:
        descriptor = os.open(node, os.O_RDWR | os.O_CLOEXEC)
    except OSError:
        return None

    try:
        chipset = _param(descriptor, I915_PARAM_CHIPSET_ID)
        # Another chip id means this node belongs to another card.
        if expected_device_id is not None and chipset != expected_device_id:
            return None
        return DeviceInfo(
            chipset_id=chipset,
            eu_total=_param(descriptor, I915_PARAM_EU_TOTAL),
            subslices=_param(descriptor, I915_PARAM_SUBSLICE_TOTAL),
            local_memory_bytes=_local_memory(descriptor),
        )
    finally:
        os.close(descriptor)


# DRM_IOCTL_I915_QUERY with DRM_I915_QUERY_MEMORY_REGIONS (<drm/i915_drm.h>,
# Linux 7.1's UAPI headers): the regions the driver probed, each with its
# class; I915_MEMORY_CLASS_DEVICE is a dedicated card's own memory.
DRM_I915_QUERY = 0x39
DRM_I915_QUERY_MEMORY_REGIONS = 4
I915_MEMORY_CLASS_DEVICE = 1


class _QueryItem(ctypes.Structure):
    """`struct drm_i915_query_item`."""

    _fields_ = [("query_id", ctypes.c_uint64), ("length", ctypes.c_int32),
                ("flags", ctypes.c_uint32), ("data_ptr", ctypes.c_uint64)]


class _Query(ctypes.Structure):
    """`struct drm_i915_query`."""

    _fields_ = [("num_items", ctypes.c_uint32), ("flags", ctypes.c_uint32),
                ("items_ptr", ctypes.c_uint64)]


class _RegionInfo(ctypes.Structure):
    """`struct drm_i915_memory_region_info`: 88 bytes."""

    _fields_ = [("memory_class", ctypes.c_uint16), ("memory_instance", ctypes.c_uint16),
                ("rsvd0", ctypes.c_uint32), ("probed_size", ctypes.c_uint64),
                ("unallocated_size", ctypes.c_uint64), ("rsvd1", ctypes.c_uint64 * 8)]


# `struct drm_i915_query_memory_regions`'s head: the count and three reserved.
_REGIONS_HEAD = 16


def _local_memory(descriptor: int) -> Optional[int]:
    """The device-local memory the driver probed, in bytes, or None.

    The query is asked twice: first with no buffer, for the size the answer
    takes, then with one. A kernel without the query, or a GPU without
    device-local memory (an integrated one), gives None.
    """
    item = _QueryItem(query_id=DRM_I915_QUERY_MEMORY_REGIONS)
    query = _Query(num_items=1, items_ptr=ctypes.addressof(item))
    try:
        if fcntl.ioctl(descriptor, _QUERY_ORDER, query) != 0 or item.length <= _REGIONS_HEAD:
            return None
        buffer = ctypes.create_string_buffer(item.length)
        item.data_ptr = ctypes.addressof(buffer)
        if fcntl.ioctl(descriptor, _QUERY_ORDER, query) != 0 or item.length <= _REGIONS_HEAD:
            return None
    except (OSError, ValueError):
        return None
    return local_memory_of(buffer.raw)


def local_memory_of(answer: bytes) -> Optional[int]:
    """The total of the device-local regions in a
    `drm_i915_query_memory_regions`."""
    if len(answer) < _REGIONS_HEAD:
        return None
    count = int.from_bytes(answer[:4], "little")
    size = ctypes.sizeof(_RegionInfo)
    room = (len(answer) - _REGIONS_HEAD) // size
    total = sum(region.probed_size for region in (
        _RegionInfo.from_buffer_copy(answer, _REGIONS_HEAD + n * size)
        for n in range(min(count, room)))
        if region.memory_class == I915_MEMORY_CLASS_DEVICE)
    return total or None


def _param(descriptor: int, which: int) -> Optional[int]:
    """A single GETPARAM; unknown parameters answer with an error."""
    value = ctypes.c_int32(0)
    request = _Request(which, ctypes.pointer(value))
    try:
        if fcntl.ioctl(descriptor, _ORDER, request) != 0:
            return None
    except (OSError, ValueError):
        return None
    # No GPU has zero units: the driver answers 0 when it knows the parameter
    # but has no value for it.
    return value.value or None


_ORDER = iowr("d", DRM_COMMAND_BASE + DRM_I915_GETPARAM, ctypes.sizeof(_Request))
_QUERY_ORDER = iowr("d", DRM_COMMAND_BASE + DRM_I915_QUERY, ctypes.sizeof(_Query))
