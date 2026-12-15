"""Nothing in the folder Silux is opened from is imported or loaded.

Two ways it was (found in a security review on 15 December 2026):
- the AppRun's `PYTHONPATH="$AQUI/usr/lib/python:$PYTHONPATH"`, with no
  PYTHONPATH in the environment, ended in «:», and an empty entry is the
  current folder: before the standard library. The same with
  LD_LIBRARY_PATH, for the dynamic loader;
- every Python child of Silux was `python -m silux.…`, which puts the
  current folder first.
A `json.py` in Descargas, opening the AppImage from there, ran. And the
start itself imported `runpy` before taking the folder out: Python 3.10,
the compat AppImage's, loads it from the path, so a `runpy.py` ran.
"""

import ast
import os
import pathlib
import subprocess
import sys
import tempfile
import unittest

from silux import annex, pychild

ROOT = pathlib.Path(__file__).resolve().parent.parent
MARK = "SILUX_IMPORTED_FROM_HERE"


def _builder():
    import importlib.util

    spec = importlib.util.spec_from_file_location(
        "build_appimage", ROOT / "tools" / "build_appimage.py")
    builder = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(builder)
    return builder


def _marking(name: str) -> str:
    """A module that leaves a mark in the folder it is run from."""
    return f"import pathlib\npathlib.Path({MARK!r}).write_text({name!r})\n"


def _apprun_environment(inherited: dict[str, str]) -> tuple[str, dict[str, str]]:
    """The AppDir and the environment the AppRun's exports leave, started
    with `inherited` and a PATH."""
    exports = _builder().APPRUN.split("ARRANQUE=")[0]
    with tempfile.TemporaryDirectory(prefix=".mount_silux") as appdir:
        script = pathlib.Path(appdir) / "AppRun"
        script.write_text(exports + "\nenv -0\n")
        done = subprocess.run(["sh", str(script)], capture_output=True, check=True,
                              env={"PATH": os.environ.get("PATH", "/usr/bin:/bin"), **inherited})
        appdir = str(pathlib.Path(appdir).resolve())
    env = dict(line.split("=", 1) for line in done.stdout.decode().split("\0") if "=" in line)
    return appdir, env


class TestTheAppRun(unittest.TestCase):

    def test_silux_starts_as_its_children_do(self):
        self.assertIn(f"ARRANQUE='{pychild.START}'\n", _builder().APPRUN)

    def test_no_empty_entry_with_nothing_inherited(self):
        _, env = _apprun_environment({})
        for name in ("PYTHONPATH", "LD_LIBRARY_PATH"):
            with self.subTest(variable=name):
                self.assertNotIn("", env[name].split(":"), env[name])

    def test_the_user_s_pythonpath_is_not_inherited(self):
        """The AppImage brings all its Python needs; what the user had could
        hold an empty entry, which is the current folder."""
        appdir, env = _apprun_environment({"PYTHONPATH": "/somewhere/else:"})
        self.assertEqual(env["PYTHONPATH"], f"{appdir}/usr/lib/python")

    def test_no_user_site_and_no_current_folder_first(self):
        """The user's site-packages runs its .pth files at start; and from
        3.11 on, Python itself leaves the current folder out."""
        _, env = _apprun_environment({})
        self.assertEqual(env.get("PYTHONNOUSERSITE"), "1")
        self.assertEqual(env.get("PYTHONSAFEPATH"), "1")


class TestTheStart(unittest.TestCase):

    def test_it_imports_nothing_before_cleaning_the_path(self):
        """Only `sys`, which is built in, comes before the path is cleaned:
        what isn't built in or frozen is looked for on the path."""
        body = ast.parse(pychild.START).body
        cleaning = next(i for i, node in enumerate(body) if "sys.path" in ast.unparse(node))
        imported = [alias.name for node in body[:cleaning]
                    if isinstance(node, (ast.Import, ast.ImportFrom)) for alias in node.names]
        self.assertEqual(imported, ["sys"])

    def test_a_runpy_in_the_current_folder_is_not_run(self):
        with tempfile.TemporaryDirectory() as here:
            (pathlib.Path(here) / "runpy.py").write_text(_marking("runpy"))
            subprocess.run(pychild.command("json.tool"), cwd=here, input="{}",
                           capture_output=True, text=True, timeout=30)
            self.assertFalse((pathlib.Path(here) / MARK).exists())

    def test_with_a_safe_path_what_pythonpath_gives_stays(self):
        """With PYTHONSAFEPATH (the AppRun sets it) there is no current
        folder first: taking out the first entry took out Silux's own."""
        with tempfile.TemporaryDirectory() as given, tempfile.TemporaryDirectory() as here:
            (pathlib.Path(given) / "silux_probe_module.py").write_text("print('found')\n")
            done = subprocess.run(
                pychild.command("silux_probe_module"), cwd=here, capture_output=True,
                text=True, timeout=30,
                env=dict(os.environ, PYTHONPATH=given, PYTHONSAFEPATH="1"))
        self.assertEqual(done.stdout.strip(), "found", done.stderr)


class TestTheChildren(unittest.TestCase):

    def test_a_module_in_the_current_folder_is_not_imported(self):
        """`json.tool` run from a folder holding a `json.py` that leaves a
        mark: the child imports the real one."""
        with tempfile.TemporaryDirectory() as here:
            (pathlib.Path(here) / "json.py").write_text(_marking("json"))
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
                [sys.executable, "-c", pychild.START, "silux.pychild"],
                cwd=here, env=env, capture_output=True, text=True, timeout=30)
        self.assertEqual(done.returncode, 0, done.stderr)


if __name__ == "__main__":
    unittest.main()
