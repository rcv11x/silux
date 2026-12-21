"""A dump's os-release is its distribution's, the same on every machine.

A machine called like its distribution («archlinux») had its name replaced
everywhere by Silux builds older than the rule that takes it for a common
name: the report then carried Arch's own os-release rewritten («silux-pc.org»
for archlinux.org, «LOGO=silux-pc-logo»). A report made by such a build still
turns into a dump with it, and the distribution's logo is looked for by the
wrong name. The machine's own name may be replaced; the distribution's file
never names the machine.
"""

import unittest

from silux import privacidad
from tests.test_equipos import volcados

OS_RELEASES = ("etc/os-release", "usr/lib/os-release")


class TestTheDistributionsFileIsItsOwn(unittest.TestCase):

    def test_no_dump_s_os_release_carries_the_machine_s_example_name(self):
        for folder in volcados():
            for name in OS_RELEASES:
                path = folder / name
                if not path.is_file():
                    continue
                with self.subTest(dump=folder.name, file=name):
                    self.assertNotIn(privacidad.HOST_NAME, path.read_text(errors="replace"))


if __name__ == "__main__":
    unittest.main()
