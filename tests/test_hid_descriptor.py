"""What a HID device is, by its report descriptor.

A power supply, a security key and a gamepad were all «HID device»: their
class says no more. Their descriptor does, and anyone can read it. The ones
here were read from real devices, whole or up to where they matter; the
power supply's and the touch ones' opening is the specification's.
"""

import json
import os
import pathlib
import tempfile
import unittest

from silux import hid_descriptor, render, sysroot, volcado
from silux.providers.devices import ConnectedDevices
from silux.ui import icons
from tests.test_equipos import EQUIPOS

# A YubiKey's two: the keyboard it types with and its FIDO interface.
OTP = bytes.fromhex(
    "05010906a101050719e029e71500250175019508810295017508810195057501050819012905910295017503"
    "910195067508150025650507190029658100090375089508b102c0")
FIDO = bytes.fromhex(
    "06d0f10901a1010920150026ff007508954081020921150026ff00750895409102c0")
# A receiver's mouse, with its pointer inside, and a gamepad's dongle, whose
# only page is its maker's.
MOUSE = bytes.fromhex(
    "05010902a1010901a100951075011500250105091901291081029502751016018026ff7f0501093009318106"
    "950175081581257f093881069501050c0a38028106c00600ff09f175089505150026ff008100c0")
MAKERS = bytes.fromhex(
    "06a0ff0901a1018502150026ff00190129027508953f81028581150026ff00190129027508953f9102c0")
# A keyboard's third interface: it declares a mouse first, a power button,
# media keys and a keyboard (cut inside the last one, as it was read).
MANY = bytes.fromhex(
    "05010902a10185020901a100050919012905150025019505750181029501750381010501093009311581257f"
    "95027508810609381581257f950175088106050c0a38021581257f950175088106c0c005010980a101850319"
    "012ab700150126b700950175108100c0050c0901a101850419012aa002150126a002950175108100c0050109"
    "06a1018505050719e029e7150025019508750181020507190029ef1500250195f0750181020508190129059505")

MOUSE_USAGE, KEYBOARD_USAGE, FIDO_USAGE = (0x01, 0x02), (0x01, 0x06), (0xF1D0, 0x01)


def opening(page: int, usage: int) -> bytes:
    """A usage page, a usage, and an application collection with nothing in."""
    return bytes((0x06, page & 0xFF, page >> 8, 0x09, usage, 0xA1, 0x01, 0xC0))


class TestReading(unittest.TestCase):

    def test_real_ones(self):
        for data, found in ((OTP, {KEYBOARD_USAGE}), (FIDO, {FIDO_USAGE}), (MOUSE, {MOUSE_USAGE}),
                            (MAKERS, {(0xFFA0, 0x01)}),
                            (MANY, {MOUSE_USAGE, KEYBOARD_USAGE, (0x01, 0x80), (0x0C, 0x01)})):
            with self.subTest(found=found):
                self.assertEqual(hid_descriptor.applications(data), found)

    def test_the_forms_the_specification_allows(self):
        for case, data in {
                "a usage with its page": bytes.fromhex("0b0600 0100a101c0".replace(" ", "")),
                "a long item before": bytes.fromhex("fe0210aabb") + opening(0x01, 0x06),
                "a page kept and brought back": bytes.fromhex("0501a40684ffb40906a101c0"),
                "the first of two usages": bytes.fromhex("050109060902a101c0")}.items():
            with self.subTest(case=case):
                self.assertEqual(hid_descriptor.applications(data), {KEYBOARD_USAGE})

    def test_what_is_no_descriptor_breaks_nothing(self):
        for data in (b"", b"\x05", b"\xfe", b"\xfe\xff", b"\xa1\x01", b"\xc0" * 50, b"\xb4\xb4",
                     b"\xff" * 9000, bytes(range(256)), OTP[:7]):
            with self.subTest(data=data[:8]):
                hid_descriptor.applications(data)
        # Cut, what came before still counts; a physical collection isn't one.
        self.assertEqual(hid_descriptor.applications(MANY[:20]), {MOUSE_USAGE})
        self.assertEqual(hid_descriptor.applications(bytes.fromhex("05010902a100c0")), set())


class TestDeciding(unittest.TestCase):

    def test_each_kind(self):
        for page, usage, kind in ((0x84, 0x04, "ups"), (0x01, 0x05, "gamepad"),
                                  (0x01, 0x04, "gamepad"), (0x0D, 0x04, "touchscreen"),
                                  (0x0D, 0x05, "touchpad"), (0x0D, 0x01, "tablet"),
                                  (0x59, 0x01, "lights"), (0x8C, 0x02, "barcode"),
                                  (0xF1D0, 0x01, "security_key"), (0x01, 0x06, "keyboard")):
            with self.subTest(kind=kind):
                usages = hid_descriptor.applications(opening(page, usage))
                self.assertEqual(hid_descriptor.kind(usages, "input"), kind)

    def test_with_all_of_them_and_not_the_first(self):
        said = hid_descriptor.applications(MANY)
        # Its boot protocol says keyboard: the mouse it also declares doesn't
        # change it. Without one, it is both.
        self.assertIsNone(hid_descriptor.kind(said, "keyboard"))
        self.assertEqual(hid_descriptor.kind(said, "input"), "keyboard_mouse")
        # A key that types its codes is a key.
        both = hid_descriptor.applications(OTP) | hid_descriptor.applications(FIDO)
        self.assertEqual(hid_descriptor.kind(both, "keyboard"), "security_key")

    def test_what_says_no_more_stays_a_hid_device(self):
        for case, usages in {
                "nothing read": set(), "its maker's page": hid_descriptor.applications(MAKERS),
                "media keys alone": {(0x0C, 0x01)}, "a power button": {(0x01, 0x80)},
                "a pen, a tablet's or the screen's": {(0x0D, 0x02)},
                "a power supply that isn't a UPS": {(0x84, 0x05)},
                "two things at once": {(0x01, 0x05), (0x84, 0x04)}}.items():
            with self.subTest(case=case):
                self.assertIsNone(hid_descriptor.kind(usages, "input"))

    def test_each_has_its_word_in_both_languages_and_no_wrong_icon(self):
        from silux.model import UsbDevice

        for kind in set(hid_descriptor.KINDS.values()):
            with self.subTest(kind=kind):
                device = UsbDevice(port="1-1", kind=kind)
                self.assertNotEqual(render.USB_KINDS[kind], "usb.kind.other")
                self.assertIn(icons.usb_icon(device), {
                    "security_key": {"dev.key"}, "gamepad": {"dev.gamepad"},
                    "lights": {"dev.lights"}, "keyboard": {"dev.keyboard"},
                    "mouse": {"dev.mouse"}}.get(kind, {None}))


def _plug(root: pathlib.Path, port: str, *interfaces) -> None:
    """A USB device under `root` with these HID interfaces: (its boot
    protocol, its descriptor or None)."""
    device = root / "sys/devices/pci0000:00/usb9" / port
    for number, (protocol, descriptor) in enumerate(interfaces):
        interface = device / f"{port}:1.{number}"
        # The kernel numbers them one after another, on the whole machine.
        hid = interface / f"0003:1050:0402.{int(port[-1]) * 16 + number:04X}"
        hid.mkdir(parents=True)
        (interface / "bInterfaceClass").write_text("03\n")
        (interface / "bInterfaceProtocol").write_text(f"{protocol}\n")
        if descriptor is not None:
            (hid / "report_descriptor").write_bytes(descriptor)
            listed = root / "sys/bus/hid/devices"
            listed.mkdir(parents=True, exist_ok=True)
            (listed / hid.name).symlink_to(os.path.relpath(hid, listed))
    for name, text in (("idVendor", "1050"), ("idProduct", "0402"), ("speed", "12"),
                       ("product", "Something"), ("manufacturer", "Somebody")):
        (device / name).write_text(f"{text}\n")
    (root / "sys/bus/usb/devices" / port).symlink_to(
        os.path.relpath(device, root / "sys/bus/usb/devices"))


class TestOnAMachine(unittest.TestCase):

    def _kinds(self, *plugged) -> dict:
        with volcado.mounted(EQUIPOS / "ryzen5-2500u"):
            root = pathlib.Path(os.environ[sysroot.VARIABLE])
            for number, interfaces in enumerate(plugged, 1):
                _plug(root, f"9-{number}", *interfaces)
            provider = ConnectedDevices()
            first = {d.port: d.kind for d in provider._usb()}
            self.assertEqual({d.port: d.kind for d in provider._usb()}, first)
        return [first[f"9-{number}"] for number in range(1, len(plugged) + 1)]

    def test_in_all_its_interfaces(self):
        self.assertEqual(self._kinds(
            (("00", opening(0x84, 0x04)),),                    # a UPS
            (("01", OTP), ("00", FIDO)),                       # a key that types
            (("00", FIDO),),                                   # and one that doesn't
            (("01", OTP), ("00", MAKERS), ("00", MANY)),       # a keyboard
            (("00", MAKERS),), (("00", None),)),               # nothing more to say
            ["ups", "security_key", "security_key", "keyboard", "input", "input"])

    def test_a_descriptor_that_comes_later(self):
        """The HID driver may take the device after the USB one is listed."""
        with volcado.mounted(EQUIPOS / "ryzen5-2500u"):
            root = pathlib.Path(os.environ[sysroot.VARIABLE])
            _plug(root, "9-1", ("00", None))
            provider = ConnectedDevices()
            kind = lambda: next(d.kind for d in provider._usb() if d.port == "9-1")
            self.assertEqual(kind(), "input")
            [hid] = (root / "sys/devices/pci0000:00/usb9/9-1/9-1:1.0").glob("0003:*")
            (hid / "report_descriptor").write_bytes(FIDO)
            self.assertEqual(kind(), "security_key")

    def test_a_dump_brings_every_one_but_a_paired_device_s(self):
        with volcado.mounted(EQUIPOS / "ryzen5-2500u"), tempfile.TemporaryDirectory() as out:
            root = pathlib.Path(os.environ[sysroot.VARIABLE])
            _plug(root, "9-1", ("01", OTP), ("00", MANY))
            listed = root / "sys/bus/hid/devices"
            # On Bluetooth, and on a receiver, whose own is kept.
            for where in ("virtual/misc/uhid/0005:05AC:0255.0010",
                          "pci0000:00/usb9/9-1/9-1:1.1/0003:1050:0402.0011/0003:046D:4082.0012"):
                paired = root / "sys/devices" / where
                paired.mkdir(parents=True)
                (paired / "report_descriptor").write_bytes(OTP)
                (listed / paired.name).symlink_to(os.path.relpath(paired, listed))
            self.assertEqual({pathlib.Path(p).parent.name for p in volcado._hid_extras()},
                             {"0003:1050:0402.0010", "0003:1050:0402.0011"})
            folder = volcado.dump("x", pathlib.Path(out), own={})
            kept = {p.parent.name: p.read_bytes() for p in folder.rglob("report_descriptor")}
            manifest = json.loads((folder / volcado.MANIFEST).read_text(encoding="utf-8"))
        self.assertEqual(kept, {"0003:1050:0402.0010": OTP, "0003:1050:0402.0011": MANY})
        self.assertNotIn("quitados", manifest)


if __name__ == "__main__":
    unittest.main()
