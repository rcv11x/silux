"""The child that asks the graphics drivers loads them with the system's
libraries, not the AppImage's.

It runs Silux's own Python, so it keeps that Python's environment; but the
drivers are the system's, and with the AppImage's `LD_LIBRARY_PATH` in front
they can load its older copies of their libraries.
"""

import unittest
from unittest import mock

from silux import gpuapi

APPDIR = "/tmp/.mount_siluxAbC"
INSIDE = {
    "SILUX_APPDIR": APPDIR,
    "PYTHONHOME": f"{APPDIR}/usr",
    "PYTHONPATH": f"{APPDIR}/usr/lib/python",
    "PATH": "/usr/bin",
}


class TestTheChildsEnvironment(unittest.TestCase):

    def test_the_appimages_libraries_go(self):
        env = gpuapi.child_environment({
            **INSIDE, "LD_LIBRARY_PATH":
                f"{APPDIR}/usr/lib:{APPDIR}/usr/lib/python/PySide6/Qt/lib:/opt/rocm/lib"})
        # What the user had stays.
        self.assertEqual(env["LD_LIBRARY_PATH"], "/opt/rocm/lib")

    def test_with_nothing_of_the_users_there_is_none(self):
        env = gpuapi.child_environment({**INSIDE, "LD_LIBRARY_PATH": f"{APPDIR}/usr/lib"})
        self.assertNotIn("LD_LIBRARY_PATH", env)

    def test_its_python_keeps_its_own(self):
        env = gpuapi.child_environment({**INSIDE, "LD_LIBRARY_PATH": f"{APPDIR}/usr/lib"})
        self.assertEqual(env["PYTHONHOME"], f"{APPDIR}/usr")
        self.assertTrue(env["PYTHONPATH"].startswith(f"{APPDIR}/usr/lib/python"))

    def test_outside_an_appimage_nothing_changes(self):
        base = {"LD_LIBRARY_PATH": "/opt/rocm/lib", "PATH": "/usr/bin"}
        self.assertEqual(gpuapi.child_environment(base), base)

    def test_query_launches_the_child_with_it(self):
        inside = {**INSIDE, "LD_LIBRARY_PATH": f"{APPDIR}/usr/lib"}
        with mock.patch.dict("os.environ", inside, clear=True), \
                mock.patch.object(gpuapi.subprocess, "run",
                                  side_effect=OSError("not launched")) as run:
            gpuapi.query()
        env = run.call_args.kwargs["env"]
        self.assertNotIn("LD_LIBRARY_PATH", env)
        self.assertEqual(env["PYTHONHOME"], f"{APPDIR}/usr")


if __name__ == "__main__":
    unittest.main()
