"""What the graphics APIs say of each card.

Asking is costly (the three drivers add up to 118 MB resident), so
`silux.gpuapi` does it in a separate process and only the result arrives.

The kernel says what is installed; OpenGL, Vulkan and OpenCL say what can be
done with it: API versions, not registers.

It also settles what sysfs cannot: `pci.ids` may give one name for three
models («Radeon RX 9070/9070 XT/9070 GRE»), and the driver knows which. A
name with slashes is replaced by Vulkan's; otherwise the database's stays,
which is usually fuller, with whoever built the card.
"""

from __future__ import annotations

import dataclasses
import glob
import os
import re
from typing import Optional

from .. import amdgpu, gpuapi, render, sysroot, system_deps
from ..i18n import _
from ..model import GpuApi, GpuMemory, Need, VideoCodec
from . import devicetree
from .base import Draft, Provider, read_text
from .drm import GENERIC_FRAMEBUFFER

# «AMD Radeon RX 9070 XT (RADV GFX1201)» → the parenthesis is the driver's,
# not the card's name.
_DRIVER_SUFFIX = re.compile(r"\s*\((?:RADV|LLVM|ACO|radeonsi|llvmpipe)[^)]*\)\s*$",
                              re.IGNORECASE)
# «4.6 (Compatibility Profile) Mesa 26.2.1-arch3.1» → 26.2.1-arch3.1
_MESA_VERSION = re.compile(r"Mesa\s+([\w.\-]+)")
# Mesa's own version, without the distribution's suffix: «26.2.6».
_MESA_RELEASE = re.compile(r"Mesa\s+(\d+\.\d+\.\d+)")
# Which Mesa driver answers, as each API's name for the card says it:
# Vulkan's «(RADV GFX1201)», OpenGL's «(radeonsi, gfx1201, …)».
_VULKAN_IMPLEMENTATION = re.compile(r"\((RADV|NVK|TU|V3DV|PANVK)\b")
# Kernel drivers whose cards no Vulkan driver but Mesa's drives. Intel's
# (ANV, hasvk) don't name themselves in the card's name.
_ONLY_MESA_VULKAN = ("i915", "xe")
_GL_IMPLEMENTATION = re.compile(r"\(([a-z][a-z0-9_]*)[,)]")
# Legal marks in a card's name, never a driver: Intel's Arc is «Arc(tm)».
_GL_TRADEMARKS = frozenset({"tm", "r", "c"})
# Kernel drivers whose Mesa OpenGL driver (iris, crocus) doesn't name itself
# in the card's name: only for them is EGL's display driver the card's. On
# others it names what drew the display, not the card's driver: «swrast»
# for llvmpipe, «virtio_gpu» for virgl, «zink», «d3d12».
_GL_UNNAMED = ("i915", "xe")
_ISA = re.compile(r"\b(gfx\d{3,4}[a-z]?)\b", re.I)
_NVIDIA_VERSION = re.compile(r"NVIDIA\s+(\d+\.\d+(?:\.\d+)?)")


def _gl_implementation(renderer: str) -> Optional[str]:
    """The Mesa driver OpenGL's name for the card says, or None: the first
    lowercase word opening a parenthesis that isn't a legal mark. Intel's
    iris doesn't name itself there («Mesa Intel(R) Arc(tm) A770 Graphics
    (DG2)»): better no driver than the «tm» of «Arc(tm)»."""
    return next((m.group(1) for m in _GL_IMPLEMENTATION.finditer(renderer)
                 if m.group(1) not in _GL_TRADEMARKS), None)


# The libraries that can stay silent, by `gpuapi`'s name, and the steps it
# records for them (`gpuapi._failed`).
API_NAMES = {"opengl": "OpenGL", "opencl": "OpenCL", "vaapi": "VA-API"}
API_STEPS = {
    "library": "prov.apis.step.library",
    "display": "prov.apis.step.start",
    "initialize": "prov.apis.step.start",
    "context": "prov.apis.step.context",
    "platforms": "prov.apis.step.platforms",
    "devices": "prov.apis.step.devices",
    "node": "prov.apis.step.node",
    "codecs": "prov.apis.step.codecs",
}
# OpenCL with no loader or no platform at all isn't a library that failed:
# the machine has no OpenCL, and it is said so.
NO_OPENCL_STEPS = frozenset({"library", "platforms"})
# What libva writes once it has opened a driver's file and before starting it
# (`va_openDriver`, libva 2.24).
_VAAPI_DRIVER_OPENED = "Found init function"


class GpuApis(Provider):
    """OpenGL, Vulkan and OpenCL, asked once."""

    name = "gpu-apis"
    provides = "gpus.apis"
    # API versions do not change while the program runs, and creating an
    # OpenGL context on every sample would be absurd.
    static = True

    def available(self) -> bool:
        return True

    @staticmethod
    def _note_the_silent(draft: Draft, failed: dict, drivers_said: Optional[dict] = None,
                         no_vulkan: bool = False) -> None:
        """The libraries that gave no answer, each with the step it stopped
        at, and what their drivers wrote, for the report. An answer recorded
        before this was kept has no steps: nothing is said of it, as nothing
        is known. `no_vulkan`: Vulkan's query answered with no device, which
        it does without a step (`gpuapi.vulkan`): said as OpenCL's absence.

        A notice only for what the machine should have: what nobody expects
        there (`_not_expected`) is a note of its own, which the page folds."""
        drivers_said = drivers_said or {}
        said, names, failing = [], [], {}
        if no_vulkan and "vulkan" not in failed:
            if _nobody_makes_vulkan(draft.gpus):
                draft.note("gpus.apis.vulkan", _why_not(draft.gpus),
                           _("prov.apis.novulkan.onsoc"), key="prov.apis.novulkan.onsoc",
                           title=_("prov.apis.absent.title"))
            elif "vulkan" not in expected_libraries(draft.gpus):
                draft.note("gpus.apis.vulkan", _why_not(draft.gpus), _("prov.apis.novulkan"),
                           key="prov.apis.novulkan", title=_("prov.apis.absent.title"))
            else:
                said.append(_("prov.apis.novulkan"))
                names.append("Vulkan")
        for api, step in failed.items():
            if api not in API_NAMES or step not in API_STEPS:
                continue
            if absent := _not_expected(draft.gpus, api, step, drivers_said.get(api) or ""):
                key, need, message = absent
                more = {"key": key, "title": _("prov.apis.absent.title"),
                        "detail": _silent_detail({api: step}, drivers_said)}
                # Whole paths: each note's name in the terminal is checked by
                # the paths written here.
                if api == "opencl":
                    draft.note("gpus.apis.opencl", need, message, **more)
                else:
                    draft.note("gpus.apis.vaapi", need, message, **more)
                continue
            said.append(_("prov.apis.failed.one").format(
                api=API_NAMES[api], step=_(API_STEPS[step])))
            names.append(API_NAMES[api])
            failing[api] = step
        if said:
            detail = _silent_detail(failing, drivers_said)
            # Which ones, in the notice's line; what each said, in its hint.
            draft.note("gpus.apis.failed", Need.DRIVER,
                       _("prov.apis.failed.line").format(apis=render.enumeration(names)),
                       " ".join(said), key="prov.apis.failed",
                       title=_("prov.apis.failed.title"), detail=detail)

    def collect(self, draft: Draft) -> None:
        if not draft.gpus:
            return
        if any(gpu.get("suspended") for gpu in draft.gpus):
            # Vulkan and OpenCL open every card to list them, and opening a
            # suspended card's node wakes it. Asked when it wakes: the static
            # data is read again then.
            draft.note("gpus.apis", Need.HARDWARE,
                       _("prov.apis.asleep"), _("prov.apis.asleep.hint"),
                       key="prov.apis.asleep", title=_("prov.apis.asleep.title"))
            return

        # A single call: inside, it starts a process that loads the drivers,
        # answers and dies. Why, in `silux.gpuapi`.
        data = sysroot.recorded("gpuapi", "consultar", _without_crashing, gpuapi.query) or {}
        vulkan = data.get("vulkan") or []
        opencl = data.get("opencl") or []
        opengl = data.get("opengl")
        vaapi = data.get("vaapi") or []
        rejected = data.get("vulkan_rejected") or []
        icds = data.get("vulkan_icds") or []

        if not (vulkan or opencl or opengl or vaapi):
            # Nothing answered isn't nothing installed: a query that died or
            # ran out of time (`ended`) is said as that, with how it ended in
            # the report. So is an answer recorded before the child kept each
            # API's step (no `failed`), where the libraries are installed. A
            # child that did answer, each API with its step, has none.
            installed = any(system_deps.present(key) for key in system_deps.GRAPHICS_LIBRARIES)
            if data.get("ended") or ("failed" not in data and installed):
                draft.note("gpus.apis", Need.DRIVER, _("prov.apis.noanswer"),
                           _("prov.apis.noanswer.hint"), key="prov.apis.noanswer",
                           title=_("prov.apis.failed.title"),
                           detail=f"ended={data.get('ended') or 'unknown'}")
                return
            draft.note(
                "gpus.apis", Need.DRIVER,
                _("prov.apis.none"), _("prov.apis.none.hint"),
            )
            return

        draft.capabilities.add("gpu-apis")
        # Only where the answer has the list: one recorded before is unknown.
        # What Mesa draws with the processor (llvmpipe) isn't the card's: where
        # nobody makes one for it, or a SoC's graphics lack their driver.
        rendering = [gpu for gpu in draft.gpus if _renders(gpu)]
        only_the_processors = bool(rendering) and all(
            gpu.get("on_soc") for gpu in rendering) and all(
            device.get("kind") == "CPU" for device in vulkan)
        self._note_the_silent(draft, data.get("failed") or {}, data.get("failed_said"),
                              no_vulkan="vulkan" in data and (not vulkan or only_the_processors))
        primary = _primary_index(draft.gpus)
        processors = frozenset(" ".join((entry.get("brand") or "").split())
                               for entry in draft.types.values())

        for index, gpu in enumerate(draft.gpus):
            gpu["codecs"] = _codecs_of(gpu, vaapi)
            gpu["codecs_driver"] = (_vaapi_of(gpu, vaapi) or {}).get("driver")
            apis: list[GpuApi] = []
            not_the_cards_driver: set[int] = set()

            if device := _vulkan_of(gpu, vulkan) or _vulkan_on_soc(gpu, vulkan, draft.gpus):
                implementation = _VULKAN_IMPLEMENTATION.search(device["name"] or "")
                apis.append(GpuApi(
                    name="Vulkan",
                    version=device["api_version"],
                    device=device["name"],
                    driver=_driver_version(device),
                    implementation=implementation.group(1).lower() if implementation else None,
                    # Intel's drivers don't name themselves in the card's
                    # name: the name the driver gives, as it gives it.
                    extra=None if implementation else device.get("driver_name"),
                ))
                _refine_name(gpu, device["name"], processors)
                _vulkan_memory(gpu, device)

            # OpenGL and OpenCL do not publish the PCI node, but say who
            # answers. On a hybrid laptop the card the kernel marks as primary
            # is the integrated one while the dedicated one answers: matched to
            # the primary, a Radeon's card ended with «GLSL 4.60 NVIDIA».
            if opengl and opengl.get("version") and _answers_for(
                    f"{opengl.get('renderer') or ''} {opengl.get('vendor') or ''}",
                    draft.gpus, primary, index):
                # llvmpipe is the processor drawing: in a virtual machine
                # Mesa's version showed as that of its emulated VGA.
                by_software = _vendor_of(opengl.get("renderer") or "") == "software"
                extra = " · ".join(p for p in (
                    f"GLSL {opengl['glsl']}" if opengl.get("glsl") else None,
                    _("gpu.api.software") if by_software else None) if p)
                apis.append(GpuApi(
                    name="OpenGL",
                    version=_version_only(opengl["version"]),
                    device=opengl.get("renderer"),
                    driver=_mesa(opengl["version"]),
                    # The card's name, or EGL's display driver (iris doesn't
                    # name itself in the card's name).
                    implementation=(_gl_implementation(opengl.get("renderer") or "")
                                    or (opengl.get("egl_driver")
                                        if gpu.get("driver") in _GL_UNNAMED
                                        and not by_software else None)),
                    extra=extra or None,
                ))
                if by_software:
                    not_the_cards_driver.add(len(apis) - 1)
                elif gpu.get("on_soc"):
                    # No PCI identifiers to look up: its driver's own name for
                    # it (`_name_on_soc`), and its maker, but for «Mesa», which
                    # is who writes the driver.
                    gpu["name"] = gpu.get("name") or _name_on_soc(opengl.get("renderer"))
                    if (maker := opengl.get("vendor")) and maker != "Mesa":
                        gpu["vendor"] = gpu.get("vendor") or _MAKERS.get(maker, maker)
            for device in opencl:
                if not _answers_for(f"{device.get('name') or ''} "
                                    f"{device.get('vendor') or ''}",
                                    draft.gpus, primary, index):
                    continue
                apis.append(GpuApi(
                    name="OpenCL",
                    version=_version_only(device.get("version") or ""),
                    device=device.get("name"),
                    driver=device.get("driver_version"),
                    implementation=device.get("platform"),
                    extra=_units(device),
                ))
                # What OpenCL counts does NOT go to `compute_units`, even
                # when that field is empty. Its «compute units» are those of
                # its programming model, not of the silicon: an Intel's
                # subslices (5 on an 80 EU Iris Xe), an NVIDIA's
                # multiprocessors (16 on a 2048-core RTX 3050). There they
                # carried the maker's label («5 EU», «16 CUDA cores»), false in
                # the unit, and they arrived before NVML and i915's ioctl, which
                # then could not set the right one. OpenCL's figure stays in its
                # row of the libraries table, where it is understood.

            if gpu.get("on_soc") and not gpu.get("vendor"):
                # Mesa signs a Mali's and an Apple's driver as its own.
                gpu["vendor"] = devicetree.maker_of(f"/sys/class/drm/{gpu.get('drm_node')}/device")

            if not apis:
                gpu["api_rejections"] = _rejections(gpu, draft.gpus, primary, index,
                                                    rejected, icds, bool(vulkan))
            if apis:
                gpu["apis"] = tuple(apis)
                own = [a for i, a in enumerate(apis) if i not in not_the_cards_driver]
                mesa = next((m.group(1) for a in own if a.name == "OpenGL"
                             and (m := _MESA_RELEASE.search(f"Mesa {a.driver or ''}"))
                             and "Mesa" in (opengl or {}).get("version", "")), None)
                if mesa is None and any(a.name == "Vulkan" and (
                        a.implementation or gpu.get("driver") in _ONLY_MESA_VULKAN)
                        for a in own):
                    mesa = next(a.driver for a in own if a.name == "Vulkan")
                if mesa and not gpu.get("driver_version"):
                    # The version the libraries give is Mesa's, not the kernel module's.
                    gpu["driver_version"], gpu["userspace_driver"] = mesa, "Mesa"
                gpu["driver_version"] = gpu.get("driver_version") or next(
                    (a.driver for a in own if a.driver), None)
                if gpu.get("vendor") == "AMD":
                    gpu["isa"] = next((m.group(1).lower() for a in own
                                       if (m := _ISA.search(a.device or ""))), None)


def _silent_detail(failed: dict, drivers_said: dict) -> str:
    """«vaapi=initialize; vaapi: libva info: …»: each step and what the
    driver wrote, for the report."""
    return ", ".join(f"{api}={step}" for api, step in failed.items()) + "".join(
        f"; {api}: {drivers_said[api]}" for api in failed if drivers_said.get(api))


def _renders(gpu: dict) -> bool:
    """Whether a library has a card to use here: a real one whose driver
    registers a render node, or on NVIDIA's own, which answers without it.
    What only puts out a picture (a server's ASPEED) registers none, nor
    does a card with no driver or kept for a virtual machine; and a chip's
    that has one draws through its GPU (`display_only`)."""
    if gpu.get("virtual") or gpu.get("display_only"):
        return False
    if gpu.get("driver") == "nvidia":
        return True
    node = gpu.get("drm_node")
    if not node:
        return False                        # no driver, or vfio-pci's
    # The kernel's, not /dev's: a container may not have been given the node.
    # From the card's own node and not from the PCI bus: a board's (a
    # Raspberry Pi's V3D) isn't on it.
    return bool(glob.glob(sysroot.path(f"/sys/class/drm/{node}/device/drm/renderD*")))


# «VC4», the driver's name for Broadcom's VideoCore IV: the kernel's «Broadcom
# VC4 (VideoCore4) GPU» (Documentation/devicetree/bindings/display/
# brcm,bcm2835-vc4.yaml, Linux 7.4). Mesa's renderer adds its 3D core's version.
_VIDEOCORE_4 = re.compile(r"VC4 (V3D [\d.]+)")


# A Mesa driver that signs with its own name, and the maker of the GPUs it is
# for (`fd_screen_get_vendor` and `fd_screen_get_device_vendor`,
# src/gallium/drivers/freedreno/freedreno_screen.c, Mesa 26.3). The other
# drivers for SoCs sign as «Mesa», or as the maker.
_MAKERS = {"freedreno": "Qualcomm"}


def _name_on_soc(renderer: Optional[str]) -> Optional[str]:
    """What a SoC's GPU is known as: «VideoCore IV (V3D 2.1)», or its
    driver's name for it."""
    known = _VIDEOCORE_4.fullmatch(renderer or "")
    return f"VideoCore IV ({known[1]})" if known else renderer


def _without_vaapi(gpu: dict) -> bool:
    """Whether nobody makes VA-API for this card's driver. NVIDIA's own
    doesn't bring it, nor does Mesa for a SoC's GPU, except nouveau's: only
    for r600, radeonsi, nouveau, d3d12 and virgl (meson.build,
    `with_gallium_va`, Mesa 26.2)."""
    driver = gpu.get("driver")
    return driver == "nvidia" or bool(gpu.get("on_soc")) and driver != "nouveau"


# The drivers of SoC graphics nobody makes Vulkan for: Mesa has none for the
# older Mali and Vivante's, and its Broadcom one is for V3D, not for the VC4
# before it (meson.build, `with_*_vk`, and src/broadcom/vulkan, Mesa 26.2).
WITHOUT_VULKAN = frozenset({"vc4-drm", "lima", "etnaviv"})


def _nobody_makes_vulkan(gpus: list[dict]) -> bool:
    """Whether every card that renders here is one of `WITHOUT_VULKAN`'s."""
    rendering = [gpu for gpu in gpus if _renders(gpu)]
    return bool(rendering) and all(gpu.get("driver") in WITHOUT_VULKAN for gpu in rendering)


def expected_libraries(gpus: list[dict]) -> frozenset[str]:
    """Which graphics libraries this machine should have, by
    `system_deps`'s name. OpenGL always, as Mesa draws it without a card;
    Vulkan and VA-API where some card renders on a driver that has them
    (`WITHOUT_VULKAN`, `_without_vaapi`). Never OpenCL: only compute programs
    use it. Without cards nothing is known, and they all are."""
    expected = {"egl", "opengl"}
    rendering = [gpu for gpu in gpus if _renders(gpu)]
    if not gpus or any(gpu.get("driver") not in WITHOUT_VULKAN for gpu in rendering):
        expected.add("vulkan")
    if not gpus or any(not _without_vaapi(gpu) for gpu in rendering):
        expected.add("vaapi")
    return frozenset(expected)


def _why_not(gpus: list[dict]) -> Need:
    """What a library nobody expects lacks: a driver for some card, or a card
    that can (an emulated one, one that only puts out a picture). The
    firmware's picture kept by the kernel is a card without its driver."""
    can_t = all(gpu.get("drm_node") and gpu.get("driver") not in GENERIC_FRAMEBUFFER
                and not _renders(gpu) for gpu in gpus)
    return Need.HARDWARE if can_t else Need.DRIVER


def _not_expected(gpus: list[dict], api: str, step: str,
                  said: str) -> Optional[tuple[str, Need, str]]:
    """The key, the need and the sentence of a library nobody expects here
    (`expected_libraries`), or None where its silence is a fault worth a
    notice: an OpenCL driver that is there and sees no card, or
    nvidia-vaapi-driver, which brings VA-API to NVIDIA's driver, installed
    and failing. libva says «Found init function» once it opened a driver's
    file."""
    if api == "opencl" and step in NO_OPENCL_STEPS:
        return "prov.apis.noopencl", Need.DRIVER, _("prov.apis.noopencl")
    if api != "vaapi" or "vaapi" in expected_libraries(gpus):
        return None
    why = _(API_STEPS[step])
    if any(gpu.get("driver") == "nvidia" for gpu in gpus):
        if step not in ("library", "initialize") or _VAAPI_DRIVER_OPENED in said:
            return None
        why = _("prov.apis.novaapi.nvidia")
    elif step == "initialize" and any(gpu.get("on_soc") for gpu in gpus):
        # libva looked for a driver nobody makes: the usual there, no fault.
        why = _("prov.apis.novaapi.onsoc")
    return "prov.apis.novaapi", _why_not(gpus), _("prov.apis.novaapi").format(why=why)


# The maker a Vulkan driver library is for, by its file name.
_ICD_VENDORS = (("intel", "Intel"), ("radeon", "AMD"), ("amd", "AMD"), ("nvidia", "NVIDIA"))


def _rejections(gpu: dict, gpus: list[dict], primary: int, index: int,
                rejected: list[dict], icds: list[str], vulkan_works: bool) -> tuple:
    """Why no Vulkan driver took this card, when one is installed for it.

    The driver's own words when it said them on stderr; otherwise, with
    Vulkan working for other cards and this maker's driver installed, an
    empty reason: it is there and does not accept the card.
    """
    for item in rejected:
        if _answers_for(item.get("device") or "", gpus, primary, index):
            return (("Vulkan", item.get("reason") or ""),)
    vendor = gpu.get("vendor") or ""
    installed = {maker for library in icds for word, maker in _ICD_VENDORS
                 if word in library.lower()}
    # Only with a kernel driver bound: no Vulkan driver can take a card
    # without its module, and the missing driver is what to say then.
    if vulkan_works and vendor in installed and gpu.get("driver"):
        return (("Vulkan", ""),)
    return ()


def _vulkan_memory(gpu: dict, device: dict) -> None:
    """The VRAM the driver does not publish, if Vulkan knows it.

    amdgpu writes it in sysfs and NVML gives it for NVIDIA's own driver.
    With nouveau there is neither, and a GeForce's card had no memory data.
    Vulkan lists the card's memory heaps, and it is there. It never
    overwrites what was known: the driver measures its own chip, and Vulkan
    reports what it can share out, which need not be the same.
    """
    bytes_ = device.get("device_memory_bytes")
    if not bytes_:
        return
    memory = gpu.get("memory") or GpuMemory()
    if memory.total_bytes:
        return
    # On an integrated card that heap is NOT the card's memory: it is system
    # RAM the driver lets it take (11.5 GB on a machine with 15.3 GB). As the
    # video memory's «Total» it read like a card with 11.5 GB of VRAM. The
    # model has its own field for it. When it could not be decided whether
    # it is integrated, `integrated` is None and the usual happens: guessing
    # the other way would take a dedicated card's VRAM away. A SoC's GPU has
    # none ever: it works in the system's memory.
    if gpu.get("integrated") or gpu.get("on_soc"):
        if memory.gtt_total_bytes:
            return
        gpu["memory"] = dataclasses.replace(memory, gtt_total_bytes=bytes_)
        return
    if gpu.get("vendor") == "NVIDIA" and (window := _vram_window_bytes(gpu)) \
            and window < bytes_:
        # NVIDIA's Vulkan drivers list the CPU's window into VRAM, when it is
        # smaller than VRAM, as a heap of its own besides the VRAM it maps
        # (NVK's `nvk_init_mem_heaps`): added up, an RTX 3070 of 8 GiB read
        # 8.25.
        bytes_ -= window
    gpu["memory"] = dataclasses.replace(memory, total_bytes=bytes_)


def _vram_window_bytes(gpu: dict) -> Optional[int]:
    """The size of an NVIDIA's BAR 1, the CPU's window into its VRAM, from
    the PCI node's `resource`."""
    slot = gpu.get("pci_slot")
    if not slot:
        return None
    # The PCI core's, kept from enumeration: reading it wakes nothing.
    lines = (read_text(f"/sys/bus/pci/devices/{slot}/resource") or "").splitlines()
    try:
        start, end = (int(field, 16) for field in lines[1].split()[:2])
    except (IndexError, ValueError):
        return None
    return end - start + 1 if end > start else None


# -- matching and cleaning ---------------------------------------------------

def _without_crashing(function):
    """A broken API must not take the other two down."""
    try:
        return function()
    except Exception:                                  # noqa: BLE001
        return None


def _primary_index(gpus: list[dict]) -> int:
    """The card the system uses by default, the one it booted with. A SoC's
    says none, and may be two devices: the one that draws, which is the one
    OpenGL answers for, and not the one that only puts the picture out."""
    for index, gpu in enumerate(gpus):
        if gpu.get("primary"):
            return index
    return next((index for index, gpu in enumerate(gpus)
                 if gpu.get("on_soc") and not gpu.get("display_only")), 0)


# The words that tell each maker in the text OpenGL and OpenCL return, a
# loose string and not a list of fields: «NVIDIA GeForce RTX 3050 Laptop
# GPU/PCIe/SSE2», «AMD Radeon 740M (RADV PHOENIX)», «Mesa Intel(R) Graphics
# (RPL-P)».
_VENDOR_WORDS = {
    "NVIDIA": ("nvidia", "geforce", "quadro", "tesla", "rtx ", "gtx "),
    "AMD": ("amd", "radeon", "radv", "amdgpu", "gfx1", "gfx9", "advanced micro"),
    "Intel": ("intel", "iris", "arc ", " uhd", " hd graphics", "anv"),
}
# Software rasterizers: they answer when no driver does, and are none of the
# installed cards.
_SOFTWARE_RASTERIZERS = ("llvmpipe", "softpipe", "swrast", "zink", "lavapipe")


def _vendor_of(text: str) -> Optional[str]:
    """Which maker an API's text sounds like, if any."""
    lower = text.lower()
    if any(word in lower for word in _SOFTWARE_RASTERIZERS):
        return "software"
    for name, words in _VENDOR_WORDS.items():
        if any(word in lower for word in words):
            return name
    return None


def _answers_for(text: str, gpus: list[dict], primary: int, index: int) -> bool:
    """Whether this card answers this API and not another installed one.

    With one card there is nothing to decide. With several, who it says it is
    decides: OpenGL and OpenCL publish nothing else, not the PCI node. When
    the text cannot decide, the primary card is taken, without its compute
    units.
    """
    if len(gpus) <= 1:
        return index == primary
    who = _vendor_of(text)
    if who == "software":
        return False                      # none of the installed ones
    if who is None:
        return index == primary        # no clue: as before
    candidates = [i for i, g in enumerate(gpus) if (g.get("vendor") or "") == who]
    if not candidates:
        return index == primary
    if len(candidates) == 1:
        return index == candidates[0]
    # Several from the same maker: the model breaks the tie if it shows whole.
    lower = text.lower()
    for i in candidates:
        name = (gpus[i].get("name") or "").lower()
        if name and name in lower:
            return index == i
    return index == (primary if primary in candidates else candidates[0])


def _vulkan_of(gpu: dict, devices: list[dict]) -> Optional[dict]:
    """Vulkan does publish the PCI id, so nothing is guessed here."""
    for device in devices:
        if (device.get("vendor_id") == gpu.get("vendor_id")
                and device.get("device_id") == gpu.get("device_id")):
            return device
    return None


def _vulkan_on_soc(gpu: dict, devices: list[dict], gpus: list[dict]) -> Optional[dict]:
    """The device of a SoC's GPU, which isn't on PCI and has no id to look for:
    the one that is no card's of the bus nor the processor drawing. Only where
    one GPU and one device are left, by one driver or by two: of several,
    nothing says which is whose."""
    if not gpu.get("on_soc") or not _renders(gpu):
        return None
    if sum(bool(other.get("on_soc") and _renders(other)) for other in gpus) > 1:
        return None
    left = [device for device in devices if device.get("kind") != "CPU"
            and not any(_vulkan_of(other, [device]) for other in gpus)]
    one = len({(device.get("vendor_id"), device.get("device_id")) for device in left}) == 1
    return left[0] if one else None


def _refine_name(gpu: dict, name: Optional[str],
                 processors: frozenset[str] = frozenset()) -> None:
    """Replace a name that fits several models with the driver's.

    Not with the processor's: RADV calls an integrated GPU whose marketing
    name libdrm does not know by its processor's brand.
    """
    if not name:
        return
    current = gpu.get("name")
    # A slash in the name is pci.ids's mark for «one of these».
    if current and "/" not in current:
        return
    refined = _DRIVER_SUFFIX.sub("", name).strip()
    if " ".join(refined.split()) in processors:
        return
    gpu["name"] = refined or current


def _version_only(text: str) -> Optional[str]:
    """«OpenCL 3.1» and «4.6 (Compatibility Profile) Mesa…» → «3.1» and «4.6»."""
    match = re.search(r"(\d+\.\d+(?:\.\d+)?)", text)
    return match.group(1) if match else (text.strip() or None)


def _mesa(text: str) -> Optional[str]:
    """The driver version in OpenGL's: Mesa's, or NVIDIA's («4.6.0 NVIDIA
    595.104.02»)."""
    match = _MESA_VERSION.search(text) or _NVIDIA_VERSION.search(text)
    return match.group(1) if match else None


def _units(device: dict) -> Optional[str]:
    units = device.get("compute_units")
    return (_("gpu.units.count").format(n=units)
            if units else None)


def _driver_version(device: dict) -> Optional[str]:
    """Vulkan gives the driver version in 32 bits, not packed the same by all.

    Almost all follow the API's own split (10, 10 and 12 bits), which gives
    Mesa as 26.2.1. NVIDIA's driver uses its own, and read the standard way it
    gives a number that looks like nothing. Mesa's driver for NVIDIA cards
    (NVK) packs Mesa's: the card's maker does not decide it, the driver does.
    """
    raw = device.get("driver_version")
    if not raw:
        return None
    if (device.get("vendor_id") == 0x10DE
            and not _VULKAN_IMPLEMENTATION.search(device.get("name") or "")):
        # Two digits in the last part, as NVIDIA writes it: 595.104.02.
        return f"{(raw >> 22) & 0x3FF}.{(raw >> 14) & 0xFF}.{(raw >> 6) & 0xFF:02d}"
    return f"{(raw >> 22) & 0x7F}.{(raw >> 12) & 0x3FF}.{raw & 0xFFF}"


def _vaapi_of(gpu: dict, vaapi: list) -> Optional[dict]:
    """VA-API's answer for this card's render node, and only its own.

    Nothing to guess: VA-API opens on a given node, and the node hangs from
    the card's PCI device. The opposite of OpenGL, which does not say whom
    it speaks of.
    """
    slot = gpu.get("pci_slot")
    if not slot:
        return None
    node = amdgpu.render_node(f"/sys/bus/pci/devices/{slot}")
    if not node:
        return None
    name = os.path.basename(node)
    return next((entry for entry in vaapi if entry.get("node") == name), None)


def _codecs_of(gpu: dict, vaapi: list) -> tuple[VideoCodec, ...]:
    """The codecs of this card's render node."""
    entry = _vaapi_of(gpu, vaapi)
    if entry is None:
        return ()
    return tuple(
        VideoCodec(
            name=str(c.get("name")),
            decode=bool(c.get("decode")),
            encode=bool(c.get("encode")),
            max_bit_depth=c.get("bits"),
            profiles=tuple(c.get("profiles") or ()),
        )
        for c in entry.get("codecs") or []
    )
