"""A graphics library that gives no answer says where it stopped.

The RX 7900 XTX's machine answered only Vulkan: OpenGL, OpenCL and VA-API
came back empty, and nothing said why. The child process now records the
step each one stopped at, and the graphics page says it.
"""

import unittest
from unittest import mock

from silux import gpuapi, sysroot
from silux.i18n import _
from tests.test_equipos import EQUIPOS, shared_snapshot


class TestTheChildRecordsTheStep(unittest.TestCase):

    def setUp(self):
        gpuapi._FAILED.clear()
        self.addCleanup(gpuapi._FAILED.clear)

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

    def test_an_answer_is_not_a_failure(self):
        gpuapi._FAILED["vaapi"] = "initialize"     # one card refused, another answered
        with mock.patch.multiple(gpuapi, vulkan=mock.Mock(return_value=[]),
                                 opencl=mock.Mock(return_value=[]),
                                 opengl=mock.Mock(return_value={"version": "4.6"}),
                                 vaapi=mock.Mock(return_value=[{"node": "renderD128"}]),
                                 vulkan_icds=mock.Mock(return_value=[])):
            self.assertEqual(gpuapi.in_this_process()["failed"], {})


def snapshot_answering(failed):
    """The 7900 XTX's machine with the child's answer of this version."""
    real = sysroot.recorded

    def with_steps(space, key, function, *args, **kwargs):
        answer = real(space, key, function, *args, **kwargs)
        if space == "gpuapi" and answer is not None:
            answer = {**answer, "failed": failed}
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
        snapshot = snapshot_answering({"opengl": "initialize", "opencl": "platforms",
                                       "vaapi": "initialize"})
        note = next(n for n in snapshot.notes if n.key == "prov.apis.failed")
        self.assertEqual(note.title, _("prov.apis.failed.title"))
        for api, step in (("OpenGL", "prov.apis.step.start"),
                          ("OpenCL", "prov.apis.step.platforms"),
                          ("VA-API", "prov.apis.step.start")):
            self.assertIn(_("prov.apis.failed.one").format(api=api, step=_(step)), note.message)

        from tests import pantalla, qt
        qt.app()
        with pantalla.Ventana(snapshot) as window:
            window.select_section("Gráficos")
            texts = pantalla.textos_de(window.stack.currentWidget())
        self.assertIn(_("prov.apis.failed.title"), " ".join(texts))

    def test_an_answer_recorded_before_says_nothing_it_does_not_know(self):
        snapshot = shared_snapshot(EQUIPOS / "7800x3d")
        self.assertFalse([n for n in snapshot.notes if n.key == "prov.apis.failed"])


if __name__ == "__main__":
    unittest.main()
