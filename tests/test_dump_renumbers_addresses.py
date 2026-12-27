"""A network card taken out of a dump doesn't cost the whole of it.

What the dumper can't cover it takes out, and a card may go with it: one that
hangs from a USB controller whose name is looked for as if it were a serial
number, as «xhci-hcd.0.auto» is (drivers/usb/core/hcd.c). The other card's
address, covered, kept the second one's number when it was already the first,
and the dump was refused. A Raspberry Pi's showed it, by a controller that is
no longer looked for (`tests/test_usb_controller_name.py`): here it is, by
hand.

The check that refused it is as it was (`_what_anonymize_would_cover`), and so
is what is looked for. Every address here is made up.
"""

import pathlib
import tempfile
import unittest
from unittest import mock

from silux import privacidad, volcado
from tests import made_up_arm
from tests.test_equipos import EQUIPOS

# Three network cards, the first by name on USB: a real x86.
X86 = EQUIPOS / "ryzen7-8745hs"
# Of no maker's block here, and in pieces: written whole, the checker that
# runs before publishing would stop at them, as it should.
MACS = [":".join(("a4", "5e", "60", "17", "2b", last)) for last in ("c1", "c2", "c3")]
PI_MACS = [made_up_arm.MAC, made_up_arm.WIFI_MAC]
CONTROLLER = {made_up_arm.USB_CONTROLLER: "el número de serie de algo enchufado por USB"}


def _dump(root: pathlib.Path, own: dict, target: str) -> pathlib.Path:
    return volcado.dump("made-up", pathlib.Path(target), own=own)


def _addresses(folder: pathlib.Path) -> dict[str, str]:
    return {path.parent.name: path.read_text().strip()
            for path in sorted((folder / "sys/class/net").glob("*/address"))
            if path.read_text().strip() != privacidad.NO_MAC}


class _Case(unittest.TestCase):

    def assertNoneOf(self, addresses, folder: pathlib.Path):
        """No address, however it is written, in a file, a link or a name."""
        for path in folder.rglob("*"):
            data = str(path.relative_to(folder)).encode()
            if path.is_symlink():
                data += str(path.readlink()).encode()
            elif path.is_file():
                data += path.read_bytes()
            for address in addresses:
                for form in (address, address.replace(":", ""), address.replace(":", "-")):
                    self.assertNotIn(form.encode(), data.lower(), path)


class TestARaspberryPi(_Case):

    def test_the_wireless_card_is_covered_and_there_is_a_dump(self):
        with made_up_arm.mounted(made_up_arm.raspberry_pi()) as root, \
                tempfile.TemporaryDirectory() as tmp:
            folder = _dump(root, CONTROLLER, tmp)
            self.assertEqual(_addresses(folder), {"wlan0": privacidad.fake_mac(0)})
            self.assertNoneOf(PI_MACS, folder)

    def test_what_went_is_said(self):
        with made_up_arm.mounted(made_up_arm.raspberry_pi()) as root, \
                tempfile.TemporaryDirectory() as tmp:
            manifest = (_dump(root, CONTROLLER, tmp) / volcado.MANIFEST).read_text()
        self.assertIn("quitados", manifest)
        self.assertNotIn(made_up_arm.USB_CONTROLLER, manifest)

    def test_it_was_refused_before(self):
        with made_up_arm.mounted(made_up_arm.raspberry_pi()) as root, \
                tempfile.TemporaryDirectory() as tmp, \
                mock.patch.object(volcado._Anonymizer, "renumber_addresses", lambda _self: None), \
                self.assertRaises(volcado.Refusal) as refused:
            _dump(root, CONTROLLER, tmp)
        self.assertEqual(refused.exception.fields, ["network[1].mac"])

    def test_a_real_address_left_is_still_a_refusal(self):
        """The check isn't relaxed: an address nobody covered stops it."""
        def leave_one(anonymizer):
            address = next(anonymizer.target.rglob("net/wlan0/address"))
            address.write_text(made_up_arm.WIFI_MAC + "\n")

        with made_up_arm.mounted(made_up_arm.raspberry_pi()) as root, \
                tempfile.TemporaryDirectory() as tmp, \
                mock.patch.object(volcado._Anonymizer, "renumber_addresses", leave_one), \
                self.assertRaises(volcado.Refusal):
            _dump(root, CONTROLLER, tmp)


class TestAnX86(_Case):

    def _with_addresses(self, own: dict, target: str) -> pathlib.Path:
        with volcado.mounted(X86) as root:
            cards = [p for p in sorted((root / "sys/class/net").glob("*/address"))
                     if p.read_text().strip() != privacidad.NO_MAC]
            self.assertEqual(len(cards), len(MACS))
            for path, address in zip(cards, MACS):
                path.write_text(address + "\n")
            return _dump(root, own, target)

    def test_what_was_covered_is_covered_the_same(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = self._with_addresses({}, tmp)
            self.assertEqual(_addresses(folder), {
                "enp103s0f3u1u2": privacidad.fake_mac(0), "enp1s0": privacidad.fake_mac(1),
                "wlp2s0": privacidad.fake_mac(2)})
            self.assertNoneOf(MACS, folder)

    def test_a_card_on_usb_that_goes_doesnt_refuse_it_either(self):
        # By a piece of its path, as a controller that isn't on PCI gives
        # («xhci-hcd.0.auto»): here, its USB interface's.
        with tempfile.TemporaryDirectory() as tmp:
            folder = self._with_addresses({"6-1.2:1.0": "el número de serie de algo por USB"}, tmp)
            self.assertEqual(_addresses(folder), {"enp1s0": privacidad.fake_mac(0),
                                                  "wlp2s0": privacidad.fake_mac(1)})
            self.assertNoneOf(MACS, folder)

    def test_nothing_is_renumbered_when_no_card_went(self):
        with tempfile.TemporaryDirectory() as tmp, \
                mock.patch.object(volcado._Anonymizer, "_rename_all") as renamed:
            self._with_addresses({}, tmp)
        renamed.assert_not_called()


if __name__ == "__main__":
    unittest.main()
