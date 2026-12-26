"""An ARM board's serial number stays in the machine, wherever it is read.

`tests/test_raspberry_pi_privacy.py` covers `/proc/cpuinfo` and the command
line. Here, the other two places the kernel publishes it without permissions
(the device tree's `serial-number` and `/sys/devices/soc0/serial_number`), and
every way out: the dump, the report, the JSON, the failure log and the checker
that runs before publishing.

The machine is MADE UP (`tests/made_up_arm.py`), its serial number too: these
show that Silux covers a serial number written as the kernel's code writes it.
"""

import json
import pathlib
import tempfile
import unittest
from unittest import mock

from silux import privacidad, report, volcado
from silux.model import to_jsonable
from tests import made_up_arm
from tests.made_up_arm import SERIAL
from tests.test_raspberry_pi_privacy import _checker

SHORT = SERIAL[8:]
# As free text, which U-Boot may write there: not a run of digits.
OTHER = "HKC12345XYZ"


def _everything(folder: pathlib.Path) -> bytes:
    return b"\n".join([str(p.relative_to(folder)).encode() + b"\n" + p.read_bytes()
                       for p in folder.rglob("*") if p.is_file() and not p.is_symlink()])


def _dump(files: dict, target: str) -> pathlib.Path:
    with made_up_arm.mounted(files):
        return volcado.dump("made-up", pathlib.Path(target), own={})


class TestWhereItIs(unittest.TestCase):

    def _serials(self, files: dict) -> list[str]:
        with tempfile.TemporaryDirectory() as tmp:
            return privacidad.board_serials(str(made_up_arm.write(pathlib.Path(tmp), files)))

    def test_in_each_of_the_three_places(self):
        for files in ({"proc/cpuinfo": made_up_arm.cpuinfo([(0x41, 0xD03)],
                                                          f"Serial\t\t: {OTHER}\n")},
                      made_up_arm.device_tree(serial=OTHER),
                      {"sys/devices/soc0/serial_number": OTHER + "\n"}):
            with self.subTest(sorted(files)):
                self.assertEqual(self._serials(files), [OTHER])

    def test_a_pis_also_by_its_last_eight_digits(self):
        # Its firmware's old command line writes those alone.
        self.assertEqual(self._serials(made_up_arm.device_tree()), [SERIAL, SHORT])

    def test_zeros_and_none_are_no_serial(self):
        self.assertEqual(self._serials(made_up_arm.device_tree(serial="0" * 16)), [])
        self.assertEqual(self._serials(made_up_arm.device_tree(serial=None)), [])

    def test_an_x86_has_none_of_them(self):
        from tests.test_equipos import EQUIPOS

        for name in ("i5-10400", "5800x3d"):
            with self.subTest(name):
                self.assertEqual(privacidad.board_serials(str(EQUIPOS / name)), [])


class TestTheDump(unittest.TestCase):

    def test_no_byte_of_it_reaches_the_dump(self):
        for serial in (SERIAL, OTHER):
            with self.subTest(serial), tempfile.TemporaryDirectory() as tmp:
                files = made_up_arm.raspberry_pi(serial=serial)
                files["sys/devices/soc0/serial_number"] = serial + "\n"
                everything = _everything(_dump(files, tmp)).lower()
                for form in (serial, serial[-8:], made_up_arm.MAC):
                    self.assertNotIn(form.lower().encode(), everything)

    def test_of_the_device_tree_only_what_names_the_model(self):
        # Whatever Silux comes to read: here it asks for the whole tree.
        read = volcado._to_copy(
            {f"{base}/{name}"
             for base in ("/proc/device-tree", "/sys/firmware/devicetree/base")
             for name in ("model", "compatible", "serial-number", "serial-number#1",
                          "chosen/bootargs", "chosen/kaslr-seed", "system/linux,serial",
                          "soc/ethernet@1/local-mac-address")} | {"/sys/firmware/fdt"},
            volcado._SleepingCards())
        self.assertEqual(sorted(read), [
            "/proc/device-tree/compatible", "/proc/device-tree/model",
            "/sys/firmware/devicetree/base/compatible", "/sys/firmware/devicetree/base/model"])

    def test_the_default_host_name_doesnt_spoil_the_model(self):
        """A Pi is called «raspberrypi» unless its owner says otherwise: every
        Pi's name, and part of its own `compatible`."""
        with tempfile.TemporaryDirectory() as tmp:
            folder = _dump(made_up_arm.raspberry_pi(), tmp)
            tree = folder / "proc/device-tree/compatible"
            self.assertEqual(tree.read_bytes(), b"raspberrypi,3-model-b-plus\0brcm,bcm2837\0")
            self.assertEqual((folder / "proc/sys/kernel/hostname").read_text().strip(),
                             privacidad.HOST_NAME)

    def test_a_name_somebody_chose_is_still_covered(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = _dump(made_up_arm.raspberry_pi(host="torre-de-ana"), tmp)
            self.assertNotIn(b"torre-de-ana", _everything(folder))


class TestTheOtherWaysOut(unittest.TestCase):

    def test_neither_the_json_nor_the_report_have_it(self):
        # Not even without `--anonymous`: Silux never reads it into its model.
        snapshot = made_up_arm.snapshot(made_up_arm.raspberry_pi())
        for text in (json.dumps(to_jsonable(snapshot)),
                     report.build(privacidad.anonymize(snapshot))):
            self.assertNotIn(SERIAL, text)
            self.assertNotIn(SHORT, text)

    def test_the_log_covers_it(self):
        with mock.patch.object(privacidad, "board_serials", return_value=[SERIAL, SHORT]):
            cover = privacidad.Cover()
        for text in (f"cannot parse '{SERIAL}'", f"serial=0x{SHORT.upper()}, giving up"):
            with self.subTest(text):
                self.assertNotIn(SHORT.lower(), cover.text(text).lower())

    def test_the_checker_looks_for_this_boards(self):
        with mock.patch.object(privacidad, "board_serials", return_value=[SERIAL, SHORT]):
            self.assertEqual(privacidad.of_this_machine().get(SHORT),
                             "el número de serie de la placa")


class TestTheChecker(unittest.TestCase):

    def test_a_dump_with_one_is_stopped(self):
        checker = _checker()
        for name in ("serial-number", "serial_number"):
            with self.subTest(name), tempfile.TemporaryDirectory() as tmp:
                path = pathlib.Path(tmp) / name
                path.write_bytes(SERIAL.encode() + b"\0")
                relative = f"tests/fixtures/equipos/made-up/sys/{name}"
                self.assertTrue(checker._en_un_volcado(path, relative))
                path.write_bytes(b"0" * 16 + b"\0")
                self.assertFalse(checker._en_un_volcado(path, relative))


if __name__ == "__main__":
    unittest.main()
