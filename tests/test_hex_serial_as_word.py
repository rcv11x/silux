"""A serial number that is all hexadecimal is looked for as a hexadecimal word.

A Ryzen AI 9 HX 370's dumper took out 20 files (`codec#0`, `if_inet6` and 18
PCI `resource`) for holding «a serial number»: files that are hexadecimal
through and through. A serial of hexadecimal digits only («00000001»)
turns up inside any `0x0000000000000101`, and `found_in` looked for it
anywhere. Inside a longer run of hexadecimal it is another number, as an
IPv6 address already is; anywhere else it is still found, also stuck to a
«_» or a «-» in a `by-id` name.
"""

import pathlib
import tempfile
import unittest

from silux import volcado

SERIAL = "00000001"
# What a PCI device's `resource` holds: start, end and flags, in hexadecimal.
RESOURCE = ("0x00000000fe900000 0x00000000fe907fff 0x0000000000040200\n"
            "0x0000000000000000 0x0000000000000000 0x0000000000000000\n"
            "0x000000000000f000 0x000000000000f0ff 0x0000000000000101\n")


class TestTheSearch(unittest.TestCase):

    def _found(self, files: dict[str, str], serial: str = SERIAL):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = pathlib.Path(tmp.name)
        for name, text in files.items():
            (root / name).parent.mkdir(parents=True, exist_ok=True)
            (root / name).write_text(text)
        return [path for path, _kind, _how in volcado.found_in(root, {serial: "serial"}, own={})]

    def test_inside_longer_hexadecimal_it_is_another_number(self):
        self.assertEqual(self._found({"sys/bus/pci/devices/0000:00:01.0/resource": RESOURCE}), [])

    def test_on_its_own_it_is_found(self):
        for text in (f"Serial Number: {SERIAL}\n", f"{SERIAL}\n", f"0x{SERIAL}\n"):
            with self.subTest(text=text):
                self.assertEqual(self._found({"sys/class/dmi/id/product_serial": text}),
                                 ["sys/class/dmi/id/product_serial"])

    def test_in_a_by_id_name_it_is_found(self):
        self.assertEqual(self._found({f"dev/disk/by-id/ata-SSD_{SERIAL}": "x",
                                      f"dev/disk/by-id/usb-Pen-{SERIAL}-0:0": "x"}),
                         [f"dev/disk/by-id/ata-SSD_{SERIAL}", f"dev/disk/by-id/usb-Pen-{SERIAL}-0:0"])

    def test_the_machines_own_hexadecimal_ids_follow_the_same_rule(self):
        # A machine-id, as `privacidad.of_this_machine` gives it.
        machine_id = "4a67b0823c1d4e5f8a9b0c1d2e3f4a5b"
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = pathlib.Path(tmp.name)
        (root / "inside").write_text(f"0x{machine_id}ff\n")
        (root / "alone").write_text(f"/var/log/journal/{machine_id}/\n")
        found = [path for path, _kind, _how in
                 volcado.found_in(root, {}, own={machine_id: "el identificador de la máquina"})]
        self.assertEqual(found, ["alone"])

    def test_its_utf16_form_is_still_looked_for_anywhere(self):
        # EFI variables keep their text in UTF-16, next to anything.
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = pathlib.Path(tmp.name)
        (root / "LoaderEntries").write_bytes(f"a{SERIAL}b".encode("utf-16-le"))
        found = [path for path, _kind, _how in volcado.found_in(root, {SERIAL: "serial"}, own={})]
        self.assertEqual(found, ["LoaderEntries"])

    def test_a_serial_with_other_letters_is_found_anywhere(self):
        # Not all hexadecimal: looked for as before, anywhere.
        self.assertEqual(self._found({"a": "xxS4EWNX0Rxx"}, serial="S4EWNX0R"), ["a"])


if __name__ == "__main__":
    unittest.main()
