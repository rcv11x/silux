"""An adapter named after its MAC («wlx», «enx») carries its own substitute.

The name and the address were numbered apart: the name by its place among
the interfaces named after a MAC, the address by its place among them all.
A Wi-Fi came out as «wlx00005e0053af» with «00:00:5e:00:53:b0» as its
address, the Ethernet's substitute in its name. Neither was real, but they
didn't agree.
"""

import unittest

from silux import privacidad
from tests.test_equipos import shared_snapshot, volcados


class TestEveryDump(unittest.TestCase):

    def test_the_name_and_the_address_agree_in_the_report(self):
        found = 0
        for folder in volcados():
            for interface in privacidad.anonymize(shared_snapshot(folder)).network:
                match = privacidad.MAC_IN_NAME.fullmatch(interface.name)
                if match is None or not interface.mac:
                    continue
                found += 1
                with self.subTest(folder.name, interface=interface.name):
                    self.assertEqual(match.group(2), interface.mac.replace(":", ""))
        self.assertGreater(found, 0)


if __name__ == "__main__":
    unittest.main()
