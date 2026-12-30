"""What amdgpu only reports through its ioctl.

Some of a Radeon's details are in no sysfs file: the memory type, the bus
width, how many compute units are enabled and how many ROPs it has. The
driver returns them for `DRM_IOCTL_AMDGPU_INFO`, the same query Mesa and
LACT use.

The query goes to the render node (`/dev/dri/renderD128`), which desktop
distributions leave readable by everyone so any program can draw: no root,
no `video` group, and nothing is written.
"""

from __future__ import annotations

import ctypes
import fcntl
import os
import struct
from dataclasses import dataclass
from typing import Optional

from .drmmode import iowr, render_node  # noqa: F401  render_node: drm and tests ask it here

# DRM_IOCTL_AMDGPU_INFO = DRM_IOWR(DRM_COMMAND_BASE + DRM_AMDGPU_INFO, …)
DRM_COMMAND_BASE = 0x40
DRM_AMDGPU_INFO = 0x05
AMDGPU_INFO_DEV_INFO = 0x16
# The video BIOS's identity: AMDGPU_INFO_VBIOS with its INFO subquery, which
# answers `struct drm_amdgpu_info_vbios` (name, part number, version, the
# version string and the build date), 200 bytes. Not its image.
AMDGPU_INFO_VBIOS, AMDGPU_INFO_VBIOS_INFO, VBIOS_REPLY = 0x1B, 0x3, 200
REPLY_SIZE = 1024                      # the struct is about 300 bytes

# Offsets in `struct drm_amdgpu_info_device`. The struct is ABI: the kernel
# only appends fields, so these never move. `device_id` doubles as a check:
# if it differs from sysfs, the layout is not what we expect and nothing is
# trusted.
FIELDS = {
    "device_id": 0, "chip_rev": 4, "external_rev": 8, "pci_rev": 12, "family": 16,
    "num_shader_engines": 20, "num_shader_arrays_per_engine": 24,
    "cu_active_number": 48, "enabled_rb_pipes_mask": 120, "num_rb_pipes": 124,
    "num_hw_gfx_contexts": 128, "vram_type": 176, "vram_bit_width": 180,
}
# Bit 0 of `ids_flags` (after num_hw_gfx_contexts and 4 bytes of padding) is
# AMDGPU_IDS_FLAGS_FUSION, set when the GPU is part of the processor. That is
# the reliable way to spot an APU: it carves its VRAM out of system RAM, so
# the VRAM size can't tell.
FIELDS_64 = {"max_engine_clock": 32, "max_memory_clock": 40, "ids_flags": 136}
# The caches, appended for gfx11 (older chips leave them at 0): L2 in KiB,
# the Infinity Cache («MALL») in bytes. Offsets from amdgpu_drm.h at v6.15,
# where `family` and `ids_flags` above fall at 16 and 136 too.
GL2C_CACHE_SIZE, MALL_SIZE = 404, 408

AMDGPU_IDS_FLAGS_FUSION = 0x1

VRAM_TYPES = {
    1: "GDDR1", 2: "DDR2", 3: "GDDR3", 4: "GDDR4", 5: "GDDR5", 6: "HBM",
    7: "DDR3", 8: "DDR4", 9: "GDDR6", 10: "DDR5", 11: "LPDDR4", 12: "LPDDR5",
}

# Transfers per cycle of the clock the driver reports, per memory type. This
# comes from how each memory works, checked against known cards (an RX 9070
# XT does 20 Gbps at 1258 MHz) and, for an APU's DDR4 and DDR5, against the
# speed SMBIOS gives in the same dump. A type missing here gets no bandwidth
# rather than a guessed one.
#
# Not LPDDR5: a Steam Deck's tops at 687 MHz and runs at 5500 MT/s, eight
# transfers a cycle (JEDEC's WCK:CK of 4:1), but nothing ties amdgpu's clock
# to LPDDR5's CK, and at its lower steps the ratio may be 2:1. With 2, its
# page read «1.4 Gbps efectivos» beside Memory's 5500 MT/s.
TRANSFERS = {
    "GDDR6": 16, "GDDR5": 4, "GDDR4": 4, "GDDR3": 4,
    "HBM": 2, "DDR3": 2, "DDR4": 2, "DDR5": 2, "LPDDR4": 2,
}


class _Request(ctypes.Structure):
    """`struct drm_amdgpu_info`: where to put the answer and what is asked."""

    _fields_ = [
        ("return_pointer", ctypes.c_uint64),
        ("return_size", ctypes.c_uint32),
        ("query", ctypes.c_uint32),
        # DEV_INFO takes no parameters, but the ioctl checks the size of the
        # whole struct, union included.
        ("_union", ctypes.c_uint32 * 4),
    ]


# AMDGPU_FAMILY_NV (Navi 1x and 2x) and the first revision of Navi 21,
# from which RDNA2's RB+ counts eight pixels per backend (amdgpu_drm.h and
# Mesa's amdgpu_id.h).
FAMILY_NV, NAVI21_REVISION = 143, 0x28

# The shader generation (gfx6 to gfx12) of each family DEV_INFO answers. The
# families are the kernel's `AMDGPU_FAMILY_*` (amdgpu_drm.h); which chips each
# holds, and so their generation, is Mesa's `ac_query_gpu_info`. Mesa names
# GCN chips by codename («polaris10»), never by ISA, so this is where the
# generation of a card before RDNA comes from.
GFX_GENERATION = {
    110: 6,                                 # SI
    120: 7, 125: 7,                         # CI, KV
    130: 8, 135: 8,                         # VI (Tonga, Fiji, Polaris), CZ
    141: 9, 142: 9,                         # AI (Vega), RV (Raven, Renoir)
    143: 10, 144: 10, 146: 10, 149: 10, 151: 10,  # Navi 1x/2x and RDNA 2 APUs
    145: 11, 148: 11, 150: 11,              # GC 11.0.0, 11.0.1, 11.5.0
    152: 12,                                # GC 12.0.0
}

# The dedicated cards whose last `pp_dpm_sclk` step is not their maximum:
# amdgpu writes there the game clock of the card's own table (`GameClockAc`),
# «not the peak frequency the card can achieve», and its ioctl's
# `max_engine_clock` repeats it. Each with the first kernel where it is so
# on all of them:
# - RDNA 3 (145), Linux 6.3: smu_v13_0_0_ppt.c (Navi 31 and 32) since 6.2,
#   commit 7a18e089eff0; smu_v13_0_7_ppt.c (Navi 33) since 6.3, 86f3a961f367.
#   Both reached 6.1's stable releases too, which a distribution's version
#   («6.1.0-28») doesn't tell.
# - RDNA 4 (152), always: smu_v14_0_2_ppt.c came with it, 3e55845c3983.
# Every other family's step is the top the firmware gives: no other file of
# the driver touches it (read at v7.3).
GAME_CLOCK_SINCE = {145: (6, 3), 152: (0, 0)}


def core_top_kind(family: Optional[int], running: Optional[tuple[int, int]]) -> str:
    """What a card's last `pp_dpm_sclk` step is, on the running kernel: its
    «maximum», its «game» clock, or a «top_step» that nothing says which of
    the two it is (an RDNA 3 card on an old kernel, a family not read or not
    in the table above)."""
    since = GAME_CLOCK_SINCE.get(family)
    if since is None:
        return "maximum" if family in GFX_GENERATION else "top_step"
    return "game" if (running or (0, 0)) >= since else "top_step"


# Renoir, Lucienne, Cezanne and Barcelo, the graphics of the Ryzen 4000 and
# 5000 APUs: AMDGPU_FAMILY_RV like Raven, from this revision on (soc15.c,
# GC 9.3.0: 0x91 or 0xa1 plus the stepping; Raven 2, the last before, 0x81).
FAMILY_RV, RENOIR_REVISION = 142, 0x91
# Their PCI IDs, amdgpu's CHIP_RENOIR (amdgpu_drv.c, Linux 7.0): the family
# comes by ioctl, and without a render node to open there is none.
RENOIR_DEVICES = frozenset({0x15E7, 0x1636, 0x1638, 0x164C})


def is_renoir(family: Optional[int], external_rev: Optional[int],
              device_id: Optional[int] = None) -> bool:
    """Whether renoir_ppt.c runs this chip's clocks and rails (Linux 7.0),
    which gives two figures under another's name:

    - as the memory's clock, UCLK and MCLK, the Infinity Fabric's
      (`renoir_get_dpm_clk_limited`, `renoir_emit_clk_levels`: `FClocks`,
      CLOCK_FCLK), and the ioctl's `max_memory_clock` with it. The two run
      alike on some machines and not on others;
    - as the graphics' voltage, `Voltage[0]`, the firmware's VDDCR_VDD
      (smu12_driver_if.h), not a rail of the graphics' own name.

    `device_id`, an AMD card's: it decides where the driver wasn't asked.
    """
    if family is None:
        return device_id in RENOIR_DEVICES
    return family == FAMILY_RV and (external_rev or 0) >= RENOIR_REVISION


# The other APUs whose «vddgfx» is `Voltage[0]` too, «VDDCR_VDD» in the
# firmware's headers of Linux 7.0: Rembrandt and Mendocino (families YC and
# GC 10.3.7: yellow_carp_ppt.c, smu13_driver_if_yellow_carp.h), Phoenix and
# Hawk Point (GC 11.0.1: smu_v13_0_4_ppt.c, smu13_driver_if_v13_0_4.h) and
# the graphics of the desktop Ryzen 7000 and 9000 (GC 10.3.6:
# smu_v13_0_5_ppt.c, smu13_driver_if_v13_0_5.h). Van Gogh has a VDDCR_GFX of
# its own, and gives that one (vangogh_ppt.c).
#
# In the same files, what gpu_metrics calls the memory's average clock is the
# current one, `MemclkFrequency`, the one `pp_dpm_mclk` reads.
SMU13_APU_FAMILIES = frozenset({146, 148, 149, 151})


def gives_vddcr_vdd(family: Optional[int], external_rev: Optional[int],
                    device_id: Optional[int] = None) -> bool:
    """Whether what amdgpu gives as this APU's graphics voltage is the
    firmware's VDDCR_VDD: with the graphics still at their lowest clock, it
    goes up and down with the processor's cores."""
    return family in SMU13_APU_FAMILIES or is_renoir(family, external_rev, device_id)


def _rops_per_backend(family: Optional[int], external_rev: Optional[int]) -> Optional[int]:
    if not family:
        return None
    if family < FAMILY_NV:
        return 4                           # GCN up to Vega and its APUs
    if family > FAMILY_NV:
        return 8                           # RDNA2 APUs, RDNA3 and RDNA4
    if external_rev is None:
        return None
    return 8 if external_rev >= NAVI21_REVISION else 4


@dataclass(frozen=True, slots=True)
class DeviceInfo:
    """What the driver knows about the chip and doesn't publish in sysfs."""

    device_id: Optional[int] = None
    family: Optional[int] = None
    vram_type: Optional[str] = None
    vram_bits: Optional[int] = None
    compute_units: Optional[int] = None
    shader_engines: Optional[int] = None
    arrays_per_engine: Optional[int] = None
    # The chip's render backends, all of them (`num_rb_pipes`); the mask says
    # which are enabled on a cut-down part.
    render_backends: Optional[int] = None
    enabled_rb_mask: Optional[int] = None
    # The chip's revision within its family: it tells RDNA2 from RDNA1.
    external_rev: Optional[int] = None
    max_engine_hz: Optional[int] = None
    max_memory_hz: Optional[int] = None
    l2_cache_bytes: Optional[int] = None
    infinity_cache_bytes: Optional[int] = None
    # None when the ioctl didn't answer, which is not the same as false.
    is_apu: Optional[bool] = None

    @property
    def rops(self) -> Optional[int]:
        """The units that write the finished pixels.

        Four per render backend, and eight from RDNA2 on (RB+). The kernel's
        count is already the whole chip's, not one shader engine's. Navi 1x
        and 2x share a family; without the revision that tells them apart,
        none.
        """
        backends = (bin(self.enabled_rb_mask).count("1") if self.enabled_rb_mask
                    else self.render_backends)
        per_backend = _rops_per_backend(self.family, self.external_rev)
        if not backends or per_backend is None:
            return None
        return backends * per_backend

    @property
    def memory_data_rate_hz(self) -> Optional[int]:
        """The effective data rate, not the command clock. None where the
        clock given as the memory's isn't (`is_renoir`)."""
        factor = TRANSFERS.get(self.vram_type or "")
        if not (factor and self.max_memory_hz) or is_renoir(self.family, self.external_rev):
            return None
        return self.max_memory_hz * factor

    @property
    def bandwidth_bytes(self) -> Optional[int]:
        """Memory bandwidth, in bytes per second."""
        if not (self.memory_data_rate_hz and self.vram_bits):
            return None
        return int(self.memory_data_rate_hz * self.vram_bits / 8)


def query(node: str, expected_device_id: Optional[int] = None) -> Optional[DeviceInfo]:
    """Ask the driver. None on any doubt, without complaining."""
    try:
        descriptor = os.open(node, os.O_RDWR | os.O_CLOEXEC)
    except OSError:
        return None

    try:
        buffer = ctypes.create_string_buffer(REPLY_SIZE)
        request = _Request(ctypes.addressof(buffer), REPLY_SIZE,
                             AMDGPU_INFO_DEV_INFO, (ctypes.c_uint32 * 4)())
        order = iowr("d", DRM_COMMAND_BASE + DRM_AMDGPU_INFO, ctypes.sizeof(_Request))
        if fcntl.ioctl(descriptor, order, request) != 0:
            return None
    except (OSError, ValueError):
        return None
    finally:
        os.close(descriptor)

    read_fields = {name: struct.unpack_from("<I", buffer, place)[0]
              for name, place in FIELDS.items()}
    # A different id means a different struct layout: every other field would
    # be read from the wrong offset.
    if expected_device_id is not None and read_fields["device_id"] != expected_device_id:
        return None

    khz = {name: struct.unpack_from("<Q", buffer, place)[0]
           for name, place in FIELDS_64.items()}
    l2_kib = struct.unpack_from("<I", buffer, GL2C_CACHE_SIZE)[0]
    mall = struct.unpack_from("<Q", buffer, MALL_SIZE)[0]
    return DeviceInfo(
        device_id=read_fields["device_id"] or None,
        family=read_fields["family"] or None,
        vram_type=VRAM_TYPES.get(read_fields["vram_type"]),
        vram_bits=read_fields["vram_bit_width"] or None,
        compute_units=read_fields["cu_active_number"] or None,
        shader_engines=read_fields["num_shader_engines"] or None,
        arrays_per_engine=read_fields["num_shader_arrays_per_engine"] or None,
        render_backends=read_fields["num_rb_pipes"] or None,
        enabled_rb_mask=read_fields["enabled_rb_pipes_mask"] or None,
        external_rev=read_fields["external_rev"],
        is_apu=bool(khz["ids_flags"] & AMDGPU_IDS_FLAGS_FUSION),
        max_engine_hz=khz["max_engine_clock"] * 1000 or None,
        max_memory_hz=khz["max_memory_clock"] * 1000 or None,
        l2_cache_bytes=l2_kib * 1024 or None,
        infinity_cache_bytes=mall or None,
    )


@dataclass(frozen=True, slots=True)
class VbiosInfo:
    """The video BIOS as the driver reads it from the card."""

    version: Optional[str] = None       # «023.008.000.068.000001»
    date: Optional[str] = None          # ISO: «2024-12-04»


def vbios(node: str) -> Optional[VbiosInfo]:
    """Ask the driver for its video BIOS's version and date."""
    try:
        descriptor = os.open(node, os.O_RDWR | os.O_CLOEXEC)
    except OSError:
        return None
    try:
        buffer = ctypes.create_string_buffer(VBIOS_REPLY)
        request = _Request(ctypes.addressof(buffer), VBIOS_REPLY, AMDGPU_INFO_VBIOS,
                           (ctypes.c_uint32 * 4)(AMDGPU_INFO_VBIOS_INFO, 0, 0, 0))
        order = iowr("d", DRM_COMMAND_BASE + DRM_AMDGPU_INFO, ctypes.sizeof(_Request))
        if fcntl.ioctl(descriptor, order, request) != 0:
            return None
    except (OSError, ValueError):
        return None
    finally:
        os.close(descriptor)

    def text(start: int, end: int) -> Optional[str]:
        return buffer.raw[start:end].split(b"\0")[0].decode("ascii", "replace").strip() or None

    # «2024/12/04 21:24»: the day is what is shown, in ISO.
    raw_date = text(168, 200) or ""
    date = raw_date[:10].replace("/", "-") if len(raw_date) >= 10 else None
    return VbiosInfo(version=text(136, 168), date=date)
