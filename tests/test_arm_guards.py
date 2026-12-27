"""Where the ARM AppImage can't go, it says why instead of «not found».

The guards run here with this machine's shell, and with what they look at put
in their place: the system's loader, its shell's first bytes, its glibc. On
the systems themselves, .github/workflows/arm-prueba.yml.
"""

import os
import pathlib
import subprocess
import tempfile
import unittest
from unittest import mock

from tools import build_appimage as build

ELF_32, ELF_64 = b"\x7fELF\x01", b"\x7fELF\x02"


class _AppRun(unittest.TestCase):

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = pathlib.Path(tmp.name)
        self.bin = self.folder / "bin"
        inside = self.folder / "silux.AppDir" / "usr" / "bin"
        for folder in (self.bin, inside):
            folder.mkdir(parents=True)
        self._program(inside / "python3", 'echo "python: $*"')
        # Never this desktop's own notices.
        self.said = self.folder / "said"
        self._program(self.bin / "notify-send",
                      f'{{ echo "$4"; echo "lib=${{LD_LIBRARY_PATH:-none}}"; }} > {self.said}')
        self.loader = self.folder / "ld-linux-aarch64.so.1"
        self.loader.touch()
        self.shell = self.folder / "their-sh"
        self.shell.write_bytes(ELF_64 + b"\x01")
        self.glibc("2.41")
        self.apprun = inside.parent.parent / "AppRun"
        script = build.write_arm_guards(build.APPRUN, "2.30")
        for real, here in (("-e /lib/ld-linux-aarch64.so.1", f"-e {self.loader}"),
                           ("head -c 5 /bin/sh", f"head -c 5 {self.shell}")):
            self.assertEqual(script.count(real), 1)
            script = script.replace(real, here)
        self.apprun.write_text(script)
        self.apprun.chmod(0o755)

    def _program(self, path: pathlib.Path, body: str) -> None:
        path.write_text(f"#!/bin/sh\n{body}\n")
        path.chmod(0o755)

    def glibc(self, version: str) -> None:
        self._program(self.bin / "getconf", f"echo glibc {version}")

    def run_it(self, *args: str, display: bool = True, language: str = "es_ES.UTF-8"):
        env = {"PATH": f"{self.bin}:/usr/bin:/bin", "HOME": str(self.folder), "LANG": language,
               "APPIMAGE": "/home/user/silux.AppImage"}
        if display:
            env["WAYLAND_DISPLAY"] = "wayland-0"
        return subprocess.run([str(self.apprun), *args], env=env, capture_output=True,
                              text=True, timeout=30)

    def assert_it_goes_on(self, done) -> None:
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn("python: ", done.stdout)
        self.assertEqual(done.stderr, "")

    def assert_it_stops(self, done, *words: str) -> None:
        self.assertEqual(done.returncode, 1)
        self.assertNotIn("python: ", done.stdout)
        for word in words:
            self.assertIn(word, done.stderr)


class TestTheSystem(_AppRun):

    def test_where_it_can_go_nothing_is_said(self):
        for args in ((), ("--report", "x.md"), ("--help",)):
            self.assert_it_goes_on(self.run_it(*args))

    def test_programs_of_32_bits(self):
        """Raspberry Pi OS (32-bit) on a Pi 4 or 5: the kernel is of 64."""
        self.loader.unlink()
        self.shell.write_bytes(ELF_32 + b"\x01")
        for args in ((), ("--report", "x.md"), ("--version",)):
            self.assert_it_stops(self.run_it(*args), "un sistema de 64 bits, y este es de 32")
        self.assert_it_stops(self.run_it(language="en_GB.UTF-8"),
                             "a 64-bit system, and this one is 32-bit")

    def test_another_c_library(self):
        """Alpine's: 64-bit programs, and no glibc."""
        self.loader.unlink()
        done = self.run_it(language="C")
        self.assert_it_stops(done, "it has no glibc library")
        self.assertNotIn("32-bit", done.stderr)

    def test_a_double_click_gets_a_notice_of_the_systems_own(self):
        """No terminal to read it in: the system's program shows it, with
        none of the AppImage's libraries."""
        self.loader.unlink()
        self.assertEqual(self.run_it().returncode, 1)
        self.assertEqual(self.said.read_text().splitlines(),
                         ["Silux no puede abrirse en este sistema: le falta la biblioteca glibc.",
                          "lib=none"])


class TestGlibc(_AppRun):

    def test_the_window_doesnt_open_on_an_older_one(self):
        self.glibc("2.28")
        self.assert_it_stops(self.run_it(), "demasiado antiguo", "glibc 2.30", "tiene la 2.28",
                             "/home/user/silux.AppImage --report informe.md")
        self.assert_it_stops(self.run_it("--page", "CPU", language="C"),
                             "this system is too old", "has 2.28")

    def test_the_terminal_does(self):
        self.glibc("2.28")
        for args in (("--report", "x.md"), ("--json",), ("--cli",), ("--help",), ("-h",)):
            with self.subTest(args):
                self.assert_it_goes_on(self.run_it(*args))
        # With nowhere to open a window, Silux goes on in the terminal.
        self.assert_it_goes_on(self.run_it(display=False))

    def test_from_the_one_it_asks_for_on(self):
        for version in ("2.30", "2.31", "2.36", "2.100", "3.0", ""):
            with self.subTest(version):
                self.glibc(version)
                self.assert_it_goes_on(self.run_it())


class TestWhichAppRunHasThem(unittest.TestCase):

    def _written(self, trial: bool) -> str:
        with tempfile.TemporaryDirectory() as tmp, \
                mock.patch.multiple(build, TRIAL=trial, APPDIR=pathlib.Path(tmp),
                                    _glibc_minima=lambda: "2.30"):
            pathlib.Path(tmp, "usr", "lib").mkdir(parents=True)
            build.escribir_metadatos()
            return pathlib.Path(tmp, "AppRun").read_text()

    def test_aarch64s_alone(self):
        self.assertIn("ld-linux-aarch64", self._written(trial=True))
        self.assertEqual(self._written(trial=False),
                         build.APPRUN.replace("# %%GUARDA%%\n", ""))

    def test_it_is_a_script_any_shell_reads(self):
        script = build.write_arm_guards(build.APPRUN, "2.30")
        self.assertNotIn("%%", script)
        done = subprocess.run(["sh", "-n"], input=script, capture_output=True, text=True,
                              env={"PATH": os.environ["PATH"]})
        self.assertEqual((done.returncode, done.stderr), (0, ""))


if __name__ == "__main__":
    unittest.main()
