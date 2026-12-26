"""Which container Silux runs in, as `systemd-detect-virt --container`
says it, from a dump's files and never the runner's."""

import builtins
import contextlib
import os
import pathlib
import tempfile
import unittest
from unittest import mock

from silux import container, sysroot


@contextlib.contextmanager
def machine(files: dict[str, str]):
    """A dump with only these files, mounted as the system."""
    with tempfile.TemporaryDirectory() as folder:
        for name, text in files.items():
            path = pathlib.Path(folder) / name.lstrip("/")
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text)
        with mock.patch.dict(os.environ, {sysroot.VARIABLE: folder}):
            sysroot.forget()
            try:
                yield
            finally:
                sysroot.forget()


class TestWhichContainer(unittest.TestCase):

    def test_lxc_and_any_container_with_systemd_inside(self):
        with machine({"/run/systemd/container": "lxc\n"}):
            self.assertEqual(container.kind(), "lxc")

    def test_systemd_nspawn_whatever_its_init(self):
        with machine({"/run/host/container-manager": "systemd-nspawn\n"}):
            self.assertEqual(container.kind(), "systemd-nspawn")

    def test_podman_and_docker_by_their_marks(self):
        with machine({"/run/.containerenv": ""}):
            self.assertEqual(container.kind(), "podman")
        with machine({"/.dockerenv": ""}):
            self.assertEqual(container.kind(), "docker")

    def test_the_engine_s_mark_before_what_an_image_brought_written(self):
        # Ubuntu's official image, run by Podman.
        with machine({"/run/systemd/container": "docker\n", "/run/.containerenv": ""}):
            self.assertEqual(container.kind(), "podman")
        with machine({"/run/systemd/container": "docker\n"}):
            self.assertEqual(container.kind(), "docker")
        # What isn't an engine is a container of its own inside another's.
        with machine({"/run/host/container-manager": "systemd-nspawn\n", "/run/.containerenv": ""}):
            self.assertEqual(container.kind(), "systemd-nspawn")

    def test_toolbx_and_distrobox_by_their_own_names(self):
        # Each with the marks its version leaves: Distrobox 1.6 on, its own
        # /.containersetupdone and Toolbx's /run/.toolboxenv, so it goes
        # first; 1.5, /run/.containersetupdone; Toolbx 0.4, /run/.toolbxenv
        # and the old /run/.toolboxenv; before 0.4, the old one alone.
        for marks, expected in (
                (("/run/.containerenv", "/.containersetupdone", "/run/.toolboxenv"), "distrobox"),
                (("/.dockerenv", "/.containersetupdone", "/run/.toolboxenv"), "distrobox"),
                (("/run/.containerenv", "/run/.containersetupdone"), "distrobox"),
                (("/run/.containerenv", "/run/.toolbxenv", "/run/.toolboxenv"), "toolbx"),
                (("/run/.containerenv", "/run/.toolbxenv"), "toolbx"),
                (("/run/.containerenv", "/run/.toolboxenv"), "toolbx")):
            with self.subTest(marks=marks), machine({m: "" for m in marks}):
                self.assertEqual(container.kind(), expected)

    def test_named_as_systemd_names_them(self):
        # «oci» by the engine's marks, as systemd's translate_name; a name
        # its table doesn't know, «container-other» (src/basic/virt.c).
        with machine({"/run/systemd/container": "oci\n", "/run/.containerenv": ""}):
            self.assertEqual(container.kind(), "podman")
        with machine({"/run/systemd/container": "oci\n"}):
            self.assertEqual(container.kind(), "container-other")
        with machine({"/run/systemd/container": "someones-box\n"}):
            self.assertEqual(container.kind(), "container-other")

    def test_wsl_is_left_out(self):
        # A virtual machine of its own; its PID namespace isn't a container.
        with machine({"/proc/sys/kernel/osrelease": "6.6.36.6-microsoft-standard-WSL2\n",
                      "/run/systemd/container": "wsl\n"}):
            self.assertIsNone(container.kind())

    def test_openvz_without_its_hosts_folder(self):
        with machine({"/proc/vz/veinfo": ""}):
            self.assertEqual(container.kind(), "openvz")
        with machine({"/proc/vz/veinfo": "", "/proc/bc/0/resources": ""}):
            self.assertIsNone(container.kind())

    def test_a_flatpak_sandbox_is_one(self):
        """Its kernel is the host's too: nothing can be loaded from there."""
        with machine({"/run/host/container-manager": "flatpak\n"}):
            self.assertEqual(container.kind(), "flatpak")

    def test_the_managers_name_before_the_containers_own(self):
        """systemd's order: what the manager writes goes first."""
        with machine({"/run/host/container-manager": "systemd-nspawn\n",
                      "/run/systemd/container": "lxc\n"}):
            self.assertEqual(container.kind(), "systemd-nspawn")

    def test_lxc_without_systemd_by_its_pid_namespace(self):
        """An Alpine LXC writes nothing: its PID namespace isn't the
        machine's first one, as systemd's last resort reads it."""
        for namespace, kind in (("pid:[4026532573]", "container-other"),
                                (container.FIRST_PID_NAMESPACE, None)):
            with self.subTest(namespace=namespace), machine({"/proc/cpuinfo": ""}):
                link = pathlib.Path(sysroot.path(container.PID_NAMESPACE))
                link.parent.mkdir(parents=True)
                link.symlink_to(namespace)
                self.assertEqual(container.kind(), kind)

    def test_a_machine_of_its_own(self):
        with machine({"/proc/cpuinfo": ""}):
            self.assertIsNone(container.kind())
            self.assertFalse(container.inside())

    def test_an_empty_file_says_nothing(self):
        with machine({"/run/systemd/container": ""}):
            self.assertIsNone(container.kind())

    def test_pid_1s_environment_is_never_opened(self):
        """It may hold a container's secrets, and a dump keeps every file
        Silux opens."""
        opened = []
        real_open = builtins.open

        def noting(file, *args, **kwargs):
            opened.append(os.fspath(file))
            return real_open(file, *args, **kwargs)

        with machine({"/proc/1/environ": "container=lxc\0PASSWORD=x\0"}), \
                mock.patch("builtins.open", noting):
            self.assertIsNone(container.kind())
        self.assertFalse([p for p in opened if p.endswith("/proc/1/environ")])

    def test_podmans_mark_is_looked_at_not_read(self):
        """It holds the container's name and id."""
        opened = []
        real_open = builtins.open

        def noting(file, *args, **kwargs):
            opened.append(os.fspath(file))
            return real_open(file, *args, **kwargs)

        with machine({"/run/.containerenv": 'name="mine"\nid="0123"\n'}), \
                mock.patch("builtins.open", noting):
            self.assertEqual(container.kind(), "podman")
        self.assertFalse([p for p in opened if p.endswith(".containerenv")])


class TestInADump(unittest.TestCase):
    """What the dumper keeps of a container, as it keeps any file Silux
    looks at: the manager's name as it is, Podman's mark empty."""

    def test_the_mark_goes_empty_and_the_name_as_it_is(self):
        from silux import volcado

        files = {"/run/.containerenv": 'engine="podman"\nname="mine"\nid="0123"\n',
                 "/run/systemd/container": "lxc\n"}
        dumped = {}
        for path, text in files.items():
            with machine({path: text}), volcado._noting() as (read_paths, _listed, checked), \
                    tempfile.TemporaryDirectory() as target:
                container.kind()
                self.assertIn(path, read_paths | checked)
                volcado._Copy(pathlib.Path(target)).copy_file(path)
                dumped[path] = (pathlib.Path(target) / path.lstrip("/")).read_text()
        self.assertEqual(dumped, {"/run/.containerenv": "", "/run/systemd/container": "lxc\n"})

    def test_the_privacy_checker_stops_a_mark_with_something_in_it(self):
        from tests.test_comprobar_privacidad import _comprobador

        checker = _comprobador()
        with tempfile.TemporaryDirectory() as folder:
            mark = pathlib.Path(folder) / ".containerenv"
            relative = "tests/fixtures/equipos/a/run/.containerenv"
            mark.write_text('name="mine"\n')
            found = checker._en_un_volcado(mark, relative)
            mark.write_text("")
            clean = checker._en_un_volcado(mark, relative)
        self.assertTrue(found)
        self.assertEqual(clean, [])


class TestTheSpdsAnswer(unittest.TestCase):

    def test_an_lxc_container_is_one_for_the_spd(self):
        from silux import spd

        with machine({"/run/systemd/container": "lxc\n"}):
            self.assertTrue(spd.in_a_container())


if __name__ == "__main__":
    unittest.main()
