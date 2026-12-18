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

    def test_openvz_without_its_hosts_folder(self):
        with machine({"/proc/vz/veinfo": ""}):
            self.assertEqual(container.kind(), "openvz")
        with machine({"/proc/vz/veinfo": "", "/proc/bc/0/resources": ""}):
            self.assertIsNone(container.kind())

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


class TestTheSpdsAnswer(unittest.TestCase):

    def test_an_lxc_container_is_one_for_the_spd(self):
        from silux import spd

        with machine({"/run/systemd/container": "lxc\n"}):
            self.assertTrue(spd.in_a_container())


if __name__ == "__main__":
    unittest.main()
