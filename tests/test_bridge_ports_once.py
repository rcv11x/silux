"""Which bridges have a wired port is worked out once a sample.

To know whether a bridge has a port with hardware behind it (and so a link
speed), the interfaces were listed once per bridge, and each one's `master`
looked at: with 22 bridges (Docker and libvirt) and 26 interfaces, 22
listings and 572 lstat a sample, growing with the square of Docker's
networks. One pass now tells every bridge.

A bridge's `brif/` names its ports, but dumps don't hold it: a folder only
seen there is mounted empty, and br0's Ethernet port would be lost.
"""

import pathlib
import unittest
from unittest import mock

from silux import volcado
from silux.providers import network
from silux.providers.base import Draft
from tests.test_equipos import EQUIPOS


class TestOnePass(unittest.TestCase):

    def test_four_bridges_one_listing(self):
        listed = []
        real = pathlib.Path.iterdir

        def counting(path):
            if path.as_posix().endswith("/sys/class/net"):
                listed.append(path)
            return real(path)

        with volcado.mounted(EQUIPOS / "ryzen9-3900x"):
            provider = network.NetworkInterfaces()
            provider.collect(Draft())          # its interfaces are found here
            listed.clear()
            draft = Draft()
            with mock.patch.object(pathlib.Path, "iterdir", counting):
                provider.collect(draft)
        # The interfaces' own listing (`Discovery`, every sample in a dump)
        # and the bridges' pass: no longer one per bridge, five here before.
        self.assertEqual(len(listed), 2)
        speeds = {i.name: i.speed_mbps for i in draft.network}
        self.assertEqual((speeds["br0"], speeds["docker0"]), (1000, None))


if __name__ == "__main__":
    unittest.main()
