"""A graphics library that gives no answer says where it stopped.

The RX 7900 XTX's machine answered only Vulkan: OpenGL, OpenCL and VA-API
came back empty, and nothing said why. The child process now records the
step each one stopped at, and the graphics page says it.
"""

import os
import unittest
from unittest import mock

from silux import gpuapi, sysroot
from silux.i18n import _
from silux.model import Need
from tests.test_equipos import EQUIPOS, shared_snapshot


class TestTheChildRecordsTheStep(unittest.TestCase):

    def setUp(self):
        def clear():
            gpuapi._FAILED.clear()
            for said in gpuapi._SAID.values():
                said.clear()
        clear()
        self.addCleanup(clear)

    def test_without_its_library(self):
        with mock.patch.object(gpuapi, "_load", return_value=None):
            self.assertIsNone(gpuapi.opengl())
            self.assertEqual(gpuapi.vaapi(), [])
            self.assertEqual(gpuapi.opencl(), [])
        self.assertEqual(gpuapi._FAILED, {"opengl": "library", "vaapi": "library",
                                          "opencl": "library"})

    def test_egl_that_does_not_start(self):
        egl = mock.Mock()
        egl.eglGetPlatformDisplay.return_value = 0x1234
        egl.eglInitialize.return_value = 0
        with mock.patch.object(gpuapi, "_load", return_value=egl):
            self.assertIsNone(gpuapi.opengl())
        self.assertEqual(gpuapi._FAILED, {"opengl": "initialize"})

    def test_what_the_driver_wrote_is_kept(self):
        """Mesa's loader says on stderr which library it couldn't open: that
        is the cause, and it goes to the report."""
        loader = (b"MESA-LOADER: failed to open radeonsi: /usr/lib/libgallium.so: "
                  b"version `ZSTD_1.5.7' not found\n")
        egl = mock.Mock()
        egl.eglGetPlatformDisplay.return_value = 0x1234

        def initialize(*_args):
            os.write(2, loader)
            return 0
        egl.eglInitialize.side_effect = initialize
        with mock.patch.object(gpuapi, "_load", return_value=egl):
            self.assertIsNone(gpuapi.opengl())
        self.assertIn("ZSTD_1.5.7", gpuapi._last_said("opengl"))
        with mock.patch.multiple(gpuapi, vulkan=mock.Mock(return_value=[]),
                                 opencl=mock.Mock(return_value=[]),
                                 opengl=mock.Mock(return_value=None),
                                 vaapi=mock.Mock(return_value=[]),
                                 vulkan_icds=mock.Mock(return_value=[])):
            answer = gpuapi.in_this_process()
        self.assertIn("ZSTD_1.5.7", answer["failed_said"]["opengl"])

    def test_an_answer_is_not_a_failure(self):
        gpuapi._FAILED["vaapi"] = "initialize"     # one card refused, another answered
        with mock.patch.multiple(gpuapi, vulkan=mock.Mock(return_value=[]),
                                 opencl=mock.Mock(return_value=[]),
                                 opengl=mock.Mock(return_value={"version": "4.6"}),
                                 vaapi=mock.Mock(return_value=[{"node": "renderD128"}]),
                                 vulkan_icds=mock.Mock(return_value=[])):
            self.assertEqual(gpuapi.in_this_process()["failed"], {})


def snapshot_answering(failed, failed_said=None):
    """The 7900 XTX's machine with the child's answer of this version."""
    real = sysroot.recorded

    def with_steps(space, key, function, *args, **kwargs):
        answer = real(space, key, function, *args, **kwargs)
        if space == "gpuapi" and answer is not None:
            answer = {**answer, "failed": failed, "failed_said": failed_said or {}}
        return answer

    from silux import volcado
    from silux.collector import Collector
    with volcado.mounted(EQUIPOS / "7800x3d"), \
            mock.patch.object(sysroot, "recorded", side_effect=with_steps):
        collector = Collector()
        try:
            return collector.snapshot()
        finally:
            collector.close()


class TestOnTheGraphicsPage(unittest.TestCase):

    def test_each_silent_library_with_its_step(self):
        loader = "MESA-LOADER: failed to open radeonsi"
        snapshot = snapshot_answering({"opengl": "initialize", "opencl": "platforms",
                                       "vaapi": "initialize"}, {"opengl": loader})
        note = next(n for n in snapshot.notes if n.key == "prov.apis.failed")
        self.assertEqual(note.title, _("prov.apis.failed.title"))
        # Which ones, in the notice's line; what each said, in its hint.
        from silux import render
        self.assertEqual(note.message, _("prov.apis.failed.line").format(
            apis=render.enumeration(["OpenGL", "VA-API"])))
        for api, step in (("OpenGL", "prov.apis.step.start"),
                          ("VA-API", "prov.apis.step.start")):
            self.assertIn(_("prov.apis.failed.one").format(api=api, step=_(step)), note.hint)
        # No OpenCL at all is a note apart; the driver's words only in the report.
        self.assertNotIn("OpenCL", note.message + note.hint)
        self.assertNotIn("opencl", note.detail)
        self.assertNotIn(loader, note.message + note.hint)
        self.assertIn(loader, note.detail)

        from tests import pantalla, qt
        qt.app()
        with pantalla.Ventana(snapshot) as window:
            window.select_section("Gráficos")
            texts = pantalla.textos_de(window.stack.currentWidget())
        self.assertIn(_("prov.apis.failed.title"), " ".join(texts))

    def test_no_opencl_loader_is_no_opencl_too(self):
        snapshot = snapshot_answering({"opencl": "library"})
        self.assertFalse([n for n in snapshot.notes if n.key == "prov.apis.failed"])
        note = next(n for n in snapshot.notes if n.path == "gpus.apis.opencl")
        self.assertEqual((note.message, note.detail), (_("prov.apis.noopencl"), "opencl=library"))

    def test_an_answer_recorded_before_says_nothing_it_does_not_know(self):
        snapshot = shared_snapshot(EQUIPOS / "7800x3d")
        self.assertFalse([n for n in snapshot.notes if n.path.startswith("gpus.apis")])


class TestWhatNobodyExpectsIsFolded(unittest.TestCase):
    """«Sin OpenCL» was a boxed notice on 33 dumped machines, most of them
    with nothing wrong. A library nobody expects there goes to the card's
    grey line; one that should answer and doesn't stays a notice."""

    def notes(self, dump):
        return {n.path: n for n in shared_snapshot(EQUIPOS / dump).notes
                if n.path.startswith("gpus.apis")}

    def shown(self, dump):
        """The boxed notices' texts and the grey line's, as the page has them."""
        from PySide6.QtWidgets import QLabel

        from silux.ui.pages.graphics import GpuSection
        from silux.ui.widgets import Notice
        from tests import pantalla, qt

        qt.app()
        with pantalla.Ventana(shared_snapshot(EQUIPOS / dump)) as window:
            window.select_section("Gráficos")
            page = window.stack.currentWidget()
            boxed = " ".join(label.text() for notice in page.findChildren(Notice)
                             if notice.objectName() == "Notice"
                             for label in notice.findChildren(QLabel))
            lines = [section._unread_line for section in page.findChildren(GpuSection)]
            grey = " ".join(label.text() for line in lines if line is not None
                            for label in line.findChildren(QLabel))
        return boxed, grey

    def test_without_an_opencl_driver_no_notice(self):
        """An old Radeon, whose driver doesn't publish its temperature: the
        grey line says both."""
        boxed, grey = self.shown("athlon-ii-x2-250u")
        self.assertNotIn("OpenCL", boxed)
        self.assertIn(_("prov.apis.noopencl"), grey)
        self.assertIn(_("gpu.unread.temp").format(driver="radeon"), grey)

    def test_vulkan_and_va_api_stay_a_notice_where_a_card_should_have_them(self):
        """A UHD 630 whose Vulkan and VA-API drivers aren't installed."""
        boxed, grey = self.shown("i5-10400-b560m")
        self.assertIn(_("prov.apis.failed.line").format(apis="Vulkan y VA-API"), boxed)
        self.assertNotIn("OpenCL", boxed)
        self.assertIn(_("prov.apis.noopencl"), grey)

    def test_an_opencl_driver_that_sees_no_card_is_a_notice(self):
        self.assertEqual(self.notes("i7-4790-void")["gpus.apis.failed"].detail, "opencl=devices")

    def test_va_api_on_nvidias_driver_alone(self):
        for dump in ("ryzen7-5800x", "i9-12900k"):
            with self.subTest(dump=dump):
                notes = self.notes(dump)
                self.assertNotIn("gpus.apis.failed", notes)
                self.assertEqual(notes["gpus.apis.vaapi"].message, _("prov.apis.novaapi").format(
                    why=_("prov.apis.novaapi.nvidia")))
                self.assertIn("vaapi=initialize", notes["gpus.apis.vaapi"].detail)

    def test_va_api_with_an_intel_beside_the_geforce(self):
        """The Intel one should have it: a notice."""
        notes = self.notes("i5-12450h-no-driver")
        self.assertIn("vaapi=initialize", notes["gpus.apis.failed"].detail)
        self.assertNotIn("gpus.apis.vaapi", notes)

    def test_nvidias_va_api_driver_installed_and_failing(self):
        """libva opened nvidia-vaapi-driver's file and it didn't start: that
        is a fault. Its words are libva's, on the RTX 3070's machine."""
        from silux.providers.gpu_apis import _not_expected

        gpus = [{"driver": "nvidia"}]
        self.assertIsNone(_not_expected(
            gpus, "vaapi", "initialize",
            "libva info: Found init function __vaDriverInit_1_0 | "
            "libva error: /usr/lib/dri/nvidia_drv_video.so init failed"))
        self.assertIsNone(_not_expected(gpus, "vaapi", "codecs", ""))

    def test_an_emulated_card_has_no_notice(self):
        notes = self.notes("qemu-kvm-virtio")
        self.assertEqual(sorted(notes),
                         ["gpus.apis.opencl", "gpus.apis.vaapi", "gpus.apis.vulkan"])
        boxed, grey = self.shown("qemu-kvm-virtio")
        self.assertNotIn("Vulkan", boxed)
        self.assertIn(_("prov.apis.novulkan"), grey)

    def test_only_opencls_loader_missing(self):
        """Once, in the grey line, with the package of its distribution
        (Gentoo); on NixOS, whose package Silux doesn't know, without one."""
        boxed, grey = self.shown("i7-10700f")
        self.assertNotIn("OpenCL", boxed)
        self.assertIn(f'{_("deps.graphics.loader").format(api="OpenCL")} '
                      + _("deps.hint").format(paquete="dev-libs/opencl-icd-loader"), grey)
        boxed, grey = self.shown("ryzen9-7950x")
        self.assertNotIn("OpenCL", boxed)
        self.assertIn(_("deps.graphics.loader").format(api="OpenCL"), grey)
        self.assertNotIn("ocl-icd", grey)
        self.assertNotIn(_("prov.apis.noopencl"), grey)

    def test_only_what_cant_is_the_hardwares(self):
        """«Este equipo no lo expone: no hay ningún driver instalado» blamed a
        GeForce for a driver nobody installed."""
        for dump, path, need in (
                ("ryzen5-4600h", "gpus.apis.opencl", Need.DRIVER),
                ("ryzen7-5800x", "gpus.apis.vaapi", Need.DRIVER),
                ("qemu-kvm-virtio", "gpus.apis.opencl", Need.DRIVER),
                ("qemu-kvm-virtio", "gpus.apis.vaapi", Need.HARDWARE),
                ("qemu-kvm-virtio", "gpus.apis.vulkan", Need.HARDWARE)):
            with self.subTest(dump=dump, path=path):
                note = self.notes(dump)[path]
                self.assertEqual((note.need, note.title),
                                 (need, _("prov.apis.absent.title")))

    def test_the_terminal_and_the_report_say_it_too(self):
        from silux import cli, report

        snapshot = shared_snapshot(EQUIPOS / "ryzen5-4600h")
        title = _("prov.apis.absent.title")
        text = " ".join(cli.dump(snapshot, cli.Style(enabled=False)).split())
        self.assertIn(f'({title}) {_("prov.apis.noopencl")}', text)
        self.assertIn(f"- `gpus.apis.opencl` ({title[:1].lower()}{title[1:]}): "
                      f'{_("prov.apis.noopencl")}', report.build(snapshot))


# A server's management card: its driver, `ast`, only puts out a picture and
# registers no render node.
ASPEED = {"vendor": "ASPEED", "name": "ASPEED Graphics Family", "driver": "ast",
          "drm_node": "card7", "pci_slot": "0000:c7:00.0", "integrated": False}
# A hypervisor's screen beside a card passed through.
QXL = {"vendor": "Red Hat", "name": "QXL", "driver": "qxl", "virtual": True,
       "drm_node": "card7", "pci_slot": "0000:00:01.0"}
# The firmware's picture, kept by the kernel over a card without its driver.
SIMPLEDRM = {"vendor": "NVIDIA", "name": "GA107M", "driver": "simpledrm",
             "drm_node": "card7", "pci_slot": "0000:c7:00.0", "integrated": False}
# No driver has taken it: no DRM node.
UNBOUND = {"vendor": "NVIDIA", "name": "GA107M", "driver": None,
           "pci_slot": "0000:c7:00.0", "integrated": False}
# Kept for a virtual machine: a driver, and no DRM node either.
PASSED_THROUGH = {"vendor": "AMD", "name": "Navi 23", "driver": "vfio-pci",
                  "pci_slot": "0000:c7:00.0", "integrated": False}


class TestACardNoLibraryUses(unittest.TestCase):
    """No dump has these cards: added to a real machine's, as its DRM
    provider would list them."""

    def notes(self, dump, added, alone=False):
        from silux import volcado
        from silux.collector import Collector
        from silux.providers.drm import DrmGpus

        real = DrmGpus.collect

        def with_it(provider, draft):
            real(provider, draft)
            if alone:
                draft.gpus.clear()
            draft.gpus.append(dict(added))

        with volcado.mounted(EQUIPOS / dump), mock.patch.object(DrmGpus, "collect", with_it):
            collector = Collector()
            try:
                return {n.path: n for n in collector.snapshot().notes
                        if n.path.startswith("gpus.apis")}
            finally:
                collector.close()

    def test_beside_a_geforce_va_api_isnt_expected_for_it(self):
        for card in (ASPEED, QXL, UNBOUND, PASSED_THROUGH):
            with self.subTest(driver=card["driver"]):
                notes = self.notes("ryzen7-5800x", card)
                self.assertNotIn("gpus.apis.failed", notes)
                self.assertEqual(notes["gpus.apis.vaapi"].need, Need.DRIVER)
                self.assertIn(_("prov.apis.novaapi.nvidia"), notes["gpus.apis.vaapi"].message)

    def test_beside_an_intel_it_still_is(self):
        for card in (ASPEED, UNBOUND):
            with self.subTest(driver=card["driver"]):
                notes = self.notes("i5-10400-b560m", card)
                self.assertIn("vaapi=initialize", notes["gpus.apis.failed"].detail)

    def test_alone_no_vulkan_is_no_notice(self):
        for card, need in ((ASPEED, Need.HARDWARE), (UNBOUND, Need.DRIVER),
                           (SIMPLEDRM, Need.DRIVER)):
            with self.subTest(driver=card["driver"]):
                notes = self.notes("i5-10400-b560m", card, alone=True)
                self.assertNotIn("gpus.apis.failed", notes)
                self.assertEqual(notes["gpus.apis.vulkan"].need, need)

    def test_a_boards_card_that_isnt_on_pci(self):
        """A Raspberry Pi's: its place is a platform device's name, looked for
        on the PCI bus, and Vulkan was folded as the hardware's. The dump's
        own node, which registers a render one."""
        dump = "i5-10400-b560m"
        node = shared_snapshot(EQUIPOS / dump).gpus[0].drm_node
        card = {"vendor": "Broadcom", "name": "V3D", "driver": "v3d", "drm_node": node,
                "pci_slot": "fec00000.v3d", "integrated": True}
        notes = self.notes(dump, card, alone=True)
        self.assertIn("gpus.apis.failed", notes)
        self.assertNotIn("gpus.apis.vulkan", notes)


if __name__ == "__main__":
    unittest.main()
