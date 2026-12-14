"""Nothing in the folder Silux is opened from is imported or loaded.

Two ways it was (found in a security review on 15 December 2026):
- the AppRun's `PYTHONPATH="$AQUI/usr/lib/python:$PYTHONPATH"`, with no
  PYTHONPATH in the environment, ended in «:», and an empty entry is the
  current folder: before the standard library. The same with
  LD_LIBRARY_PATH, for the dynamic loader;
- every Python child of Silux was `python -m silux.…`, which puts the
  current folder first.
A `json.py` in Descargas, opening the AppImage from there, ran.
"""

import os
import pathlib
import subprocess
import sys
import tempfile
import unittest

from silux import annex, pychild

ROOT = pathlib.Path(__file__).resolve().parent.parent
MARK = "SILUX_IMPORTED_FROM_HERE"


class TestTheAppRun(unittest.TestCase):

    def test_no_empty_entry_with_nothing_inherited(self):
        import importlib.util

        spec = importlib.util.spec_from_file_location(
            "build_appimage", ROOT / "tools" / "build_appimage.py")
        builder = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(builder)
        exports = builder.APPRUN.split("ARRANQUE=")[0]
        with tempfile.TemporaryDirectory(prefix=".mount_silux") as appdir:
            script = pathlib.Path(appdir) / "AppRun"
            script.write_text(exports + "\nenv -0\n")
            done = subprocess.run(["sh", str(script)], capture_output=True, check=True,
                                  env={"PATH": os.environ.get("PATH", "/usr/bin:/bin")})
        env = dict(line.split("=", 1) for line in done.stdout.decode().split("\0") if "=" in line)
        for name in ("PYTHONPATH", "LD_LIBRARY_PATH"):
            with self.subTest(variable=name):
                self.assertNotIn("", env[name].split(":"), env[name])


class TestTheChildren(unittest.TestCase):

    def test_a_module_in_the_current_folder_is_not_imported(self):
        """`json.tool` run from a folder holding a `json.py` that leaves a
        mark: the child imports the real one."""
        with tempfile.TemporaryDirectory() as here:
            (pathlib.Path(here) / "json.py").write_text(
                f"import pathlib\npathlib.Path({MARK!r}).write_text('')\n")
            subprocess.run(pychild.command("json.tool"), cwd=here, input="{}",
                           capture_output=True, text=True, timeout=30)
            self.assertFalse((pathlib.Path(here) / MARK).exists())

    def test_every_child_starts_so(self):
        self.assertEqual(annex.command(), pychild.command("silux.annex"))
        for path in ("silux/annex.py", "silux/membench.py", "silux/gpuapi.py",
                     "silux/childrun.py"):
            with self.subTest(path=path):
                self.assertNotIn('[sys.executable, "-m"', (ROOT / path).read_text())

    def test_and_a_child_still_finds_silux(self):
        """From a checkout that isn't installed: Silux's folder comes from
        PYTHONPATH, which every caller sets."""
        env = dict(os.environ, PYTHONPATH=str(ROOT))
        with tempfile.TemporaryDirectory() as here:
            done = subprocess.run(
                [sys.executable, "-c", pychild._START, "silux.pychild"],
                cwd=here, env=env, capture_output=True, text=True, timeout=30)
        self.assertEqual(done.returncode, 0, done.stderr)


if __name__ == "__main__":
    unittest.main()
