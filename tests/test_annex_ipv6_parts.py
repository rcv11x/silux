"""The parts of this machine's IPv6 addresses a dump is searched for.

An annex left out 26 files, PCI `resource` and `if_inet6`, «as giving this
machine away» (December 2026). Pairs of the interface identifier's groups
were looked for as loose text, and a pair with a group at 0 has 16 bits
that mean something: «0000e000» is in `0x000000000000e000`, a BAR's
address. Such pairs aren't looked for, and the rest only as a hexadecimal
word; the whole address and the global prefix still are.
"""

import ipaddress
import pathlib
import tempfile
import unittest
from unittest import mock

from silux import privacidad, volcado

# From the block kept for documentation (RFC 3849): one taken as global
# whose identifier has no group at 0, and one whose has, as a manual or
# DHCPv6 address does.
GLOBAL = ipaddress.IPv6Address("2001:db8:6b2c:7d00:1234:5678:9abc:def1")
LINK = ipaddress.IPv6Address("2001:db8::e000:5")
# A PCI device's resource file: its BARs' addresses.
RESOURCE = b"0x000000000000e000 0x000000000000e07f 0x0000000000040101\n"


def _parts(address: ipaddress.IPv6Address) -> dict[str, str]:
    """`_ipv6_parts`, with the documentation block taken as global: a real
    global address can't be written in the repository."""
    with mock.patch.object(ipaddress.IPv6Address, "is_global", new_callable=mock.PropertyMock,
                           return_value=address == GLOBAL):
        return privacidad._ipv6_parts(address)


def _found(files: dict[str, bytes]) -> set[str]:
    own = {**_parts(GLOBAL), **_parts(LINK)}
    with tempfile.TemporaryDirectory() as tmp:
        root = pathlib.Path(tmp)
        for relative, content in files.items():
            (root / relative).parent.mkdir(parents=True, exist_ok=True)
            (root / relative).write_bytes(content)
        return {path for path, _kind, _what in volcado.found_in(root, {}, own=own)}


class TestWhatIsNoOnesAddress(unittest.TestCase):

    def test_a_bar_s_address_is_no_part_of_one(self):
        self.assertEqual(_found({"sys/bus/pci/devices/0000:00:01.0/resource": RESOURCE}), set())

    def test_a_pair_with_a_group_at_zero_isn_t_looked_for(self):
        parts = privacidad._ipv6_parts(LINK)
        self.assertNotIn("0000e000", parts)
        self.assertNotIn("0:e000", parts)


class TestTheAddressStaysCovered(unittest.TestCase):

    def test_whole_in_if_inet6(self):
        line = GLOBAL.exploded.replace(":", "").encode() + b" 02 40 00 80 eth0\n"
        self.assertEqual(_found({"proc/net/if_inet6": line}), {"proc/net/if_inet6"})

    def test_whole_with_colons(self):
        for relative in ("proc/cmdline", "grabado.json", "errores.txt"):
            with self.subTest(file=relative):
                self.assertEqual(_found({relative: f"ip=[{GLOBAL}]\n".encode()}), {relative})

    def test_its_global_prefix_alone_and_inside_it(self):
        prefix = "2001:db8:6b2c"
        for text in (f"route {prefix}::/48\n", f"{prefix}:7d00::1\n", f"{prefix}\n"):
            with self.subTest(text=text):
                self.assertEqual(_found({"proc/net/route6": text.encode()}), {"proc/net/route6"})

    def test_a_pair_without_zeros_alone(self):
        for text in ("1234:5678\n", "id 12345678 up\n", "e000:5\n"):
            with self.subTest(text=text):
                self.assertEqual(_found({"sys/x": text.encode()}), {"sys/x"})


if __name__ == "__main__":
    unittest.main()
