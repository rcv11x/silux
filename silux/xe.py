"""A dedicated Intel card's memory, from the `xe` driver.

xe doesn't publish it in sysfs. Its device query does, on the render node
(readable by everyone, as in `i915.py`): `DRM_IOCTL_XE_DEVICE_QUERY` with
`DRM_XE_DEVICE_QUERY_MEM_REGIONS`, the regions it manages, each with its
class. `DRM_XE_MEM_REGION_CLASS_VRAM` is a dedicated card's own memory; an
integrated GPU has none. <drm/xe_drm.h>, Linux 7.1's UAPI headers.

Every xe ioctl takes a runtime PM reference (`xe_drm_ioctl`, Linux 7.3):
asked of a sleeping card, it wakes it. Ask only an awake one.
"""

from __future__ import annotations

import ctypes
import fcntl
import os
from dataclasses import dataclass
from typing import Optional

from .drmmode import iowr

DRM_COMMAND_BASE = 0x40
DRM_XE_DEVICE_QUERY = 0x00
DRM_XE_DEVICE_QUERY_MEM_REGIONS = 1
DRM_XE_MEM_REGION_CLASS_VRAM = 1


@dataclass(frozen=True)
class DeviceInfo:
    """None where the driver didn't answer."""

    vram_bytes: Optional[int] = None


class _Query(ctypes.Structure):
    """`struct drm_xe_device_query`."""

    _fields_ = [("extensions", ctypes.c_uint64), ("query", ctypes.c_uint32),
                ("size", ctypes.c_uint32), ("data", ctypes.c_uint64),
                ("reserved", ctypes.c_uint64 * 2)]


class _Region(ctypes.Structure):
    """`struct drm_xe_mem_region`: 88 bytes."""

    _fields_ = [("mem_class", ctypes.c_uint16), ("instance", ctypes.c_uint16),
                ("min_page_size", ctypes.c_uint32), ("total_size", ctypes.c_uint64),
                ("used", ctypes.c_uint64), ("cpu_visible_size", ctypes.c_uint64),
                ("cpu_visible_used", ctypes.c_uint64), ("reserved", ctypes.c_uint64 * 6)]


# `struct drm_xe_query_mem_regions`'s head: the count and its padding.
_REGIONS_HEAD = 8
_ORDER = iowr("d", DRM_COMMAND_BASE + DRM_XE_DEVICE_QUERY, ctypes.sizeof(_Query))


def query(node: str) -> Optional[DeviceInfo]:
    """Ask the driver. None on any doubt, without complaining."""
    try:
        descriptor = os.open(node, os.O_RDWR | os.O_CLOEXEC)
    except OSError:
        return None
    try:
        return DeviceInfo(vram_bytes=_vram(descriptor))
    finally:
        os.close(descriptor)


def _vram(descriptor: int) -> Optional[int]:
    """The VRAM regions' total size, or None. Asked twice: first with no
    buffer, for the size the answer takes, then with one."""
    request = _Query(query=DRM_XE_DEVICE_QUERY_MEM_REGIONS)
    try:
        if fcntl.ioctl(descriptor, _ORDER, request) != 0 or request.size <= _REGIONS_HEAD:
            return None
        buffer = ctypes.create_string_buffer(request.size)
        request.data = ctypes.addressof(buffer)
        if fcntl.ioctl(descriptor, _ORDER, request) != 0:
            return None
    except (OSError, ValueError):
        return None
    return vram_of(buffer.raw)


def vram_of(answer: bytes) -> Optional[int]:
    """The total of the VRAM regions in a `drm_xe_query_mem_regions`."""
    if len(answer) < _REGIONS_HEAD:
        return None
    count = int.from_bytes(answer[:4], "little")
    size = ctypes.sizeof(_Region)
    room = (len(answer) - _REGIONS_HEAD) // size
    total = sum(region.total_size for region in (
        _Region.from_buffer_copy(answer, _REGIONS_HEAD + n * size)
        for n in range(min(count, room)))
        if region.mem_class == DRM_XE_MEM_REGION_CLASS_VRAM)
    return total or None
