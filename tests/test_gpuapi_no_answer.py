"""«No graphics libraries» only where there are none.

A Core Ultra 9 285K with an RTX 5080, on KDE, said «This computer has no
graphics libraries… Usually a machine with no graphical environment
installed»: the process that asks them answered nothing, and nothing was
read as none, while its own report said OpenGL, Vulkan, OpenCL and VA-API
were installed. A query that didn't answer says so, and how it ended goes in
the report.
"""

import subprocess
import unittest
from unittest import mock

from silux import gpuapi
from silux.i18n import _
from silux.providers import gpu_apis
from silux.providers.base import Draft
from tests import screens
from tests.test_equipos import EQUIPOS, shared_snapshot

EMPTY = {"vulkan": [], "opencl": [], "opengl": None, "vaapi": []}


def _notes(answer: dict, installed: bool) -> dict:
    """What the provider says of an answer, by its note's message."""
    draft = Draft()
    draft.gpus.append({"name": "x", "driver": "amdgpu"})
    with mock.patch.object(gpu_apis.sysroot, "recorded", return_value=answer), \
            mock.patch.object(gpu_apis.system_deps, "present", return_value=installed):
        gpu_apis.GpuApis().collect(draft)
    return {n.message: n for n in draft.notes if n.path == "gpus.apis"}


class TestTheQueryEnds(unittest.TestCase):

    def _ended(self, **how):
        with mock.patch.object(gpuapi.subprocess, "run", **how):
            return gpuapi.query()

    def test_how_it_ended_is_kept(self):
        def completed(code, out=b""):
            return mock.Mock(return_value=subprocess.CompletedProcess([], code, out, b""))

        self.assertEqual(self._ended(side_effect=subprocess.TimeoutExpired("x", 20))["ended"],
                         "timeout")
        self.assertEqual(self._ended(side_effect=OSError)["ended"], "not started")
        self.assertEqual(self._ended(new=completed(-11))["ended"], "signal 11")
        self.assertEqual(self._ended(new=completed(1))["ended"], "exit 1")
        self.assertEqual(self._ended(new=completed(0, b"no"))["ended"], "not json")
        answered = self._ended(new=completed(0, b'{"vulkan": [], "opengl": null}'))
        self.assertNotIn("ended", answered)


class TestWhatIsSaid(unittest.TestCase):

    def test_a_query_that_ended_badly_is_no_answer(self):
        notes = _notes({**EMPTY, "ended": "timeout"}, installed=False)
        self.assertIn(_("prov.apis.noanswer"), notes)
        self.assertIn("ended=timeout", notes[_("prov.apis.noanswer")].detail)

    def test_an_answer_with_each_api_s_step_is_still_none(self):
        """A server with no driver: the child answered, every API empty with
        the step it stopped at."""
        steps = {"opengl": "library", "opencl": "library", "vaapi": "library"}
        for installed in (False, True):
            with self.subTest(installed=installed):
                notes = _notes({**EMPTY, "failed": steps}, installed=installed)
                self.assertIn(_("prov.apis.none"), notes)
                self.assertNotIn(_("prov.apis.noanswer"), notes)

    def test_an_old_answer_is_no_answer_only_where_installed(self):
        """Recorded before the child kept each API's step: no `failed`."""
        self.assertIn(_("prov.apis.noanswer"), _notes(dict(EMPTY), installed=True))
        self.assertIn(_("prov.apis.none"), _notes(dict(EMPTY), installed=False))


class TestOnThePage(unittest.TestCase):

    def test_installed_and_silent_is_no_answer(self):
        notes = {n.key for n in shared_snapshot(EQUIPOS / "core-ultra9-285k").notes}
        self.assertIn("prov.apis.noanswer", notes)
        page = screens.section("core-ultra9-285k", "Gráficos")
        self.assertIn(_("gpu.apis.noanswer"), page)
        self.assertNotIn(_("gpu.apis.none"), page)
        self.assertNotIn(_("prov.apis.none.hint"), screens.screen("core-ultra9-285k"))


if __name__ == "__main__":
    unittest.main()
