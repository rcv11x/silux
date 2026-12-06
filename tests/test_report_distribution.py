"""The report's first line names the distribution with its version once.

Most distributions already carry the version in PRETTY_NAME, so adding
VERSION_ID after it gave «Linux Mint 22.3 22.3».
"""

import unittest

from silux import render, report
from tests.per_dump import per_dump
from tests.test_equipos import shared_snapshot


def distro_line(snapshot) -> str:
    header = report._header(snapshot, anonymous=True)
    return next(line for line in header.splitlines() if line.startswith("- **Distribución:**"))


class TestTheDistributionText(unittest.TestCase):

    def test_a_name_without_its_version_takes_it(self):
        self.assertEqual(render.distribution("Gentoo Linux", "2.18"), "Gentoo Linux 2.18")
        self.assertEqual(render.distribution("TUXEDO OS", "24.04"), "TUXEDO OS 24.04")

    def test_a_name_with_its_version_keeps_it_once(self):
        for name, version in (("Linux Mint 22.3", "22.3"),
                              ("Debian GNU/Linux 13 (trixie)", "13"),
                              ("Ubuntu 24.04.5 LTS", "24.04"),
                              ("Fedora Linux 44 (KDE Plasma Desktop Edition)", "44")):
            with self.subTest(name):
                self.assertEqual(render.distribution(name, version), name)

    def test_digits_inside_another_number_are_not_the_version(self):
        self.assertEqual(render.distribution("Example 12", "2"), "Example 12 2")
        self.assertEqual(render.distribution("Example 2.18", "18"), "Example 2.18 18")

    def test_without_a_version_or_a_name(self):
        self.assertEqual(render.distribution("Arch Linux", None), "Arch Linux")
        self.assertIsNone(render.distribution(None, None))
        self.assertEqual(render.distribution(None, "13"), "13")


class TestEveryDumpNamesItsVersionOnce(unittest.TestCase):
    pass


def _check(self, folder):
    """The version, once, after the distribution's name."""
    snapshot = shared_snapshot(folder)
    system = snapshot.system
    line = distro_line(snapshot)
    self.assertIn(f":** {system.distribution}", line)
    if system.version_id:
        self.assertEqual(line.count(system.version_id), 1, line)


per_dump(TestEveryDumpNamesItsVersionOnce, "distribution_line", _check)


if __name__ == "__main__":
    unittest.main()
